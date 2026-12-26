"""One room and its race.

    lobby -> countdown -> running -> judging -> finished
      ^          |                               (any) -> aborted
      +----------+  (a player leaves and fewer than 2 remain)

Every event of a room (a message, a timer, a verdict) goes through run(), one at a time, so a
handler never sees the room change while it waits for the database. The room is the only writer of
its match row and results.
"""
import asyncio
import logging
import math
import uuid
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, NamedTuple

from core.numbers import js_round
from core.times import from_ms
from progression.avatars import avatar_name
from races.engine.clock import Timer
from races.engine.ports import JudgeResult, Message, RaceProblem, User
from races.engine.ranking import RankEntry, RankInput, Submission, rank_players
from races.engine.selection import Choice, average_rating, choose_problem, effective_rating
from races.metrics import races, submissions

if TYPE_CHECKING:
    from races.engine.manager import RoomManager

log = logging.getLogger("game")

# How long a Run may wait for its result before the player is allowed to Run again.
RUN_RESULT_TIMEOUT_MS = 60_000

Event = Callable[[], Awaitable[None]]


class Job(NamedTuple):
    id: str
    kind: str  # submit or run
    user_id: str


@dataclass
class Player:
    user: User
    avatar: str | None  # read once, when the player enters the room
    ready: bool = False
    connected: bool = True
    forfeited: bool = False  # didn't solve and left, or didn't come back in time
    left: bool = False  # left on purpose; gets no more messages from the room
    subs: list[Submission] = field(default_factory=list)
    last_submit_at: int | None = None
    last_run_at: int | None = None
    pending_run: bool = False
    grace_timer: Timer | None = None

    @property
    def solved(self) -> bool:
        return any(s.verdict == "AC" for s in self.subs)

    def stop_grace(self) -> None:
        if self.grace_timer:
            self.grace_timer.cancel()
            self.grace_timer = None


class Room:
    def __init__(self, manager: "RoomManager", room_id: str, code: str):
        self.manager = manager
        self.config, self.store, self.judge, self.clock = manager.config, manager.store, manager.judge, manager.clock
        self.id, self.code = room_id, code
        self.state = "lobby"
        self.players: dict[str, Player] = {}  # in order of arrival
        self.spectators: dict[str, None] = {}
        self.pending: dict[str, tuple[Submission, Player]] = {}  # submissions waiting for a verdict
        self.problem: RaceProblem | None = None
        self.starts_at: int | None = None
        self.ends_at: int | None = None
        self.timer: Timer | None = None  # end of the countdown, of the race or of the judging
        self._events: deque[Event] = deque()
        self._worker: asyncio.Task | None = None

    # ------------------------------------------------------------------ events

    def run(self, event: Event) -> None:
        """Runs one event after every earlier one has finished."""
        self._events.append(event)
        if self._worker is None:
            self._worker = asyncio.get_running_loop().create_task(self._work())

    async def _work(self) -> None:
        try:
            while self._events:
                try:
                    await self._events.popleft()()
                except Exception:
                    log.exception("room event failed", extra={"fields": {"room": self.id, "state": self.state}})
                    await self.abort("internal error")
        finally:
            self._worker = None

    @property
    def busy(self) -> bool:
        return self._worker is not None

    async def idle(self) -> None:
        """Returns once every queued event has run."""
        while self._worker:
            await asyncio.wait([self._worker])

    def start_timer(self, ms: int, event: Event) -> None:
        self.stop_timer()
        self.timer = self.clock.call_later(ms, lambda: self.run(event))

    def stop_timer(self) -> None:
        if self.timer:
            self.timer.cancel()
            self.timer = None

    @property
    def is_closed(self) -> bool:
        return self.state in ("finished", "aborted")

    # ------------------------------------------------------------------ membership

    async def open(self, creator: User) -> None:
        await self.store.create_match(self.id, self.code, creator.id, js_round(self.config.race_duration_ms / 1000))
        await self.add_player(creator)
        self.broadcast_state()

    async def join(self, user: User) -> None:
        if self.state != "lobby":
            return self.refuse_member(user.id, "wrong_state", "the race has already started")
        if len(self.players) >= self.config.max_players:
            return self.refuse_member(user.id, "room_full", "the room is full")
        await self.add_player(user)
        self.broadcast_state()

    def refuse_member(self, user_id: str, code: str, message: str) -> None:
        """The manager had already reserved the place for this user."""
        self.manager.player_removed(user_id, self)
        self.reject(user_id, code, message, "join")

    async def add_player(self, user: User) -> None:
        # Read here and not at connection time, so an avatar equipped since then is shown.
        try:
            avatar = await self.store.equipped_avatar(user.id)
        except Exception:
            # Only decoration: the player shows with their initials.
            log.warning("could not read the equipped avatar", exc_info=True, extra={"fields": {"userId": user.id}})
            avatar = None
        self.players[user.id] = Player(user, avatar)

    async def spectate(self, user: User) -> None:
        if self.is_closed:
            self.manager.spectator_removed(user.id, self)
            return self.reject(user.id, "room_not_found", "that race is over", "spectate")
        self.spectators[user.id] = None
        self.broadcast_state()
        self.send_race_so_far(user.id)

    async def remove_spectator(self, user_id: str) -> None:
        if user_id in self.spectators:
            del self.spectators[user_id]
            self.manager.spectator_removed(user_id, self)
            self.broadcast_state()

    def send_race_so_far(self, user_id: str, own: Player | None = None) -> None:
        """Brings a connection that arrives mid-race up to date: the problem, the board and, for a
        player, their own submissions. Same messages as live, so clients need no extra code."""
        if self.state == "running" and self.problem:
            self.send(user_id, self.problem_message(self.problem))
        if self.state not in ("running", "judging"):
            return
        ranking = self.current_ranking()
        for p in self.players.values():
            if p.subs:
                entry = next(e for e in ranking if e.user_id == p.user.id)
                total = next((s.tests_total for s in reversed(p.subs) if s.tests_total is not None), None)
                self.send(user_id, self.progress_message(p, entry, total))
        for entry in ranking:
            if entry.solved:
                self.send(user_id, self.solved_message(entry))
        for sub in own.subs if own else []:
            self.send(user_id, {"type": "submission", "roomId": self.id, "submissionId": sub.id, "receivedAt": sub.received_at})
            if sub.verdict != "pending":
                self.send_verdict(own, sub)

    async def leave(self, user: User) -> None:
        p = self.players.get(user.id)
        if not p or p.left:
            return self.reject(user.id, "not_in_room", "you are not in this room", "leave")
        await self.remove_player(p, on_purpose=True)

    async def disconnected(self, user_id: str) -> None:
        p = self.players.get(user_id)
        if not p or p.left:
            return
        p.connected = False
        if not p.solved and not p.forfeited and self.state in ("lobby", "countdown", "running"):
            p.stop_grace()
            p.grace_timer = self.clock.call_later(self.config.grace_ms, lambda: self.run(lambda: self.grace_expired(p)))
        self.broadcast_state()

    async def reconnected(self, user_id: str) -> None:
        p = self.players.get(user_id)
        if not p or p.left:
            return
        p.connected = True
        p.stop_grace()
        self.broadcast_state()
        self.send_race_so_far(user_id, p)

    async def grace_expired(self, p: Player) -> None:
        if self.players.get(p.user.id) is not p or p.connected or p.left:
            return
        if self.state in ("lobby", "countdown"):
            await self.remove_player(p, on_purpose=False)
        elif self.state == "running" and not p.solved and not p.forfeited:
            # Stays a member, so a late reconnect still shows the race; it just can't submit.
            p.forfeited = True
            self.broadcast_state()
            await self.check_end()

    async def remove_player(self, p: Player, *, on_purpose: bool) -> None:
        if self.is_closed:
            return
        p.stop_grace()
        self.manager.player_removed(p.user.id, self)
        if self.state in ("lobby", "countdown"):
            del self.players[p.user.id]
            if not self.players:
                return await self.abort("everyone left")
            if self.state == "countdown" and len(self.players) < 2:
                return await self.back_to_lobby()
            return self.broadcast_state()
        p.left = on_purpose
        if self.state == "running":
            p.connected = False
            p.forfeited = p.forfeited or not p.solved
        self.broadcast_state()
        await self.check_end()

    # ------------------------------------------------------------------ lobby -> countdown -> running

    async def set_ready(self, user: User, ready: bool) -> None:
        if self.state != "lobby":
            return self.reject(user.id, "wrong_state", "you can only ready up in the lobby", "ready")
        p = self.players.get(user.id)
        if not p:
            return self.reject(user.id, "not_in_room", "you are not a player in this room", "ready")
        p.ready = ready
        self.broadcast_state()
        if len(self.players) >= 2 and all(x.ready for x in self.players.values()):
            await self.start_countdown()

    async def start_countdown(self) -> None:
        ids = list(self.players)
        ratings = await self.store.player_ratings(ids)
        start = self.config.start_rating
        target = average_rating([ratings[i].rating if i in ratings else start for i in ids], start)
        candidates = await self.store.problem_candidates(ids)
        choices = [Choice(c.id, effective_rating(c, self.config.problem_min_games), c.last_seen_at) for c in candidates]
        picked = choose_problem(choices, target, self.manager.random)
        if not picked:
            return self.cannot_start("no_problem", "no approved problem is available yet")
        try:
            self.problem = await self.store.load_problem(picked)
        except Exception:
            # A broken bank entry shouldn't end the room: the players can try again.
            log.exception("could not load the selected problem", extra={"fields": {"room": self.id, "problem": picked}})
            return self.cannot_start("server_error", "the selected problem could not be loaded, ready up again")
        self.starts_at = self.clock.now() + self.config.countdown_ms
        self.ends_at = self.starts_at + self.config.race_duration_ms
        self.state = "countdown"
        await self.store.set_match_state(self.id, "countdown", problem_id=picked, starts_at=from_ms(self.starts_at), ends_at=from_ms(self.ends_at))
        self.broadcast_state()
        self.start_timer(self.config.countdown_ms, self.start_race)

    def cannot_start(self, code: str, message: str) -> None:
        for p in self.players.values():
            p.ready = False
        self.broadcast({"type": "error", "code": code, "message": message, "re": "ready"})
        self.broadcast_state()

    async def back_to_lobby(self) -> None:
        self.stop_timer()
        self.state = "lobby"
        self.problem = self.starts_at = self.ends_at = None
        for p in self.players.values():
            p.ready = False
        await self.store.set_match_state(self.id, "lobby", problem_id=None, starts_at=None, ends_at=None)
        self.broadcast_state()

    async def start_race(self) -> None:
        if self.state != "countdown":
            return
        self.state = "running"
        await self.store.add_match_players(self.id, list(self.players))
        await self.store.set_match_state(self.id, "running")
        self.broadcast_state()
        self.broadcast(self.problem_message(self.problem))
        log.info("race started", extra={"fields": {"room": self.id, "players": len(self.players), "problem": self.problem.title}})
        self.start_timer(self.ends_at - self.clock.now(), self.end_race)

    # ------------------------------------------------------------------ running: Run and Submit

    async def run_samples(self, user: User, lang: str, code: str, at: int) -> None:
        p = self.racer(user.id, "run", at)
        if not p or not self.valid_code(user.id, lang, code, "run"):
            return
        # A lost result (the judge or Redis restarted) blocks Run for a while, not forever.
        since_last = math.inf if p.last_run_at is None else at - p.last_run_at
        if (p.pending_run and since_last < RUN_RESULT_TIMEOUT_MS) or since_last < self.config.run_cooldown_ms:
            return self.reject(user.id, "rate_limited", "wait for your previous Run", "run")
        p.pending_run, p.last_run_at = True, at
        try:
            await self.enqueue(Job(str(uuid.uuid4()), "run", user.id), lang, code)
        except Exception:
            p.pending_run = False
            log.exception("could not queue a Run", extra={"fields": {"room": self.id}})
            self.reject(user.id, "server_error", "the judge queue is unavailable, try again", "run")

    async def submit(self, user: User, lang: str, code: str, received_at: int) -> None:
        p = self.racer(user.id, "submit", received_at)
        if not p or not self.valid_code(user.id, lang, code, "submit"):
            return
        if p.last_submit_at is not None and received_at - p.last_submit_at < self.config.submit_cooldown_ms:
            return self.reject(user.id, "rate_limited", "you are submitting too fast", "submit")
        sub = Submission(str(uuid.uuid4()), received_at)
        try:
            await self.store.insert_submission(sub.id, self.id, user.id, lang, code, from_ms(received_at))
        except Exception:
            log.exception("could not store a submission", extra={"fields": {"room": self.id}})
            return self.reject(user.id, "server_error", "your submission could not be saved, try again", "submit")
        p.subs.append(sub)
        p.last_submit_at = received_at
        self.pending[sub.id] = (sub, p)
        self.send(user.id, {"type": "submission", "roomId": self.id, "submissionId": sub.id, "receivedAt": received_at})
        try:
            await self.enqueue(Job(sub.id, "submit", user.id), lang, code)
        except Exception:
            log.exception("could not queue a submission", extra={"fields": {"room": self.id}})
            self.pending.pop(sub.id, None)
            await self.apply_verdict(p, sub, JudgeResult(sub.id, error="judge queue unavailable"))

    async def enqueue(self, job: Job, lang: str, code: str) -> None:
        self.manager.track(job, self)
        run = job.kind == "run"
        await self.judge.enqueue(
            {
                "id": job.id,
                "kind": "judge",
                "lang": lang,
                "code": code,
                "limits": self.problem.limits,
                "tests": self.problem.sample_tests if run else self.problem.hidden_tests,
                "includeOutput": run,
            }
        )

    def racer(self, user_id: str, re: str, at: int) -> Player | None:
        """The player who may Run or Submit now, or None after telling them why not."""
        p = self.players.get(user_id)
        if not p or p.left:
            self.reject(user_id, "not_in_room", "you are not a player in this room", re)
        elif self.state != "running" or at >= self.ends_at:
            self.reject(user_id, "wrong_state", "the race is not running", re)
        elif p.forfeited:
            self.reject(user_id, "wrong_state", "you forfeited this race", re)
        elif p.solved:
            self.reject(user_id, "already_solved", "you already solved this problem", re)
        else:
            return p
        return None

    def valid_code(self, user_id: str, lang: str, code: str, re: str) -> bool:
        if lang not in self.config.languages:
            self.reject(user_id, "unsupported_lang", f"supported languages: {', '.join(self.config.languages)}", re)
        elif len(code.encode("utf-8", "surrogatepass")) > self.config.max_code_bytes:
            self.reject(user_id, "too_large", f"code is limited to {self.config.max_code_bytes} bytes", re)
        else:
            return True
        return False

    # ------------------------------------------------------------------ verdicts

    async def on_judge_result(self, job: Job, result: JudgeResult) -> None:
        if job.kind == "run":
            return self.on_run_result(job, result)
        if job.id not in self.pending or self.state not in ("running", "judging"):
            return
        sub, p = self.pending.pop(job.id)
        await self.apply_verdict(p, sub, result)
        if self.state == "judging" and not self.pending:
            await self.finish()
        else:
            await self.check_end()

    def on_run_result(self, job: Job, result: JudgeResult) -> None:
        p = self.players.get(job.user_id)
        if not p:
            return
        p.pending_run = False
        if result.error is not None:
            return self.reject(job.user_id, "judge_error", "your Run could not be judged, try again", "run")
        message = {"type": "run_result", "roomId": self.id, "verdict": result.verdict, "tests": result.tests or []}
        self.send(job.user_id, with_compile_output(message, result.compile_output))

    async def apply_verdict(self, p: Player, sub: Submission, result: JudgeResult) -> None:
        if result.error is not None:
            # Not judged, so it isn't a rejected Submit. The player can submit again.
            sub.verdict = "dropped"
        else:
            sub.verdict, sub.tests_passed, sub.tests_total = result.verdict, result.tests_passed, result.tests_total
        submissions.labels(sub.verdict).inc()
        await self.store.set_verdict(sub.id, sub.verdict, sub.tests_passed, sub.tests_total)
        self.send_verdict(p, sub, result.compile_output)
        if sub.verdict == "dropped":
            return
        entry = next(e for e in self.current_ranking() if e.user_id == p.user.id)
        self.broadcast(self.progress_message(p, entry, sub.tests_total))
        # Announced when this submission becomes the player's accepted one: their first AC by
        # receive time, which can arrive after a later one was judged.
        if entry.accepted_submission_id == sub.id:
            self.broadcast(self.solved_message(entry))

    def send_verdict(self, p: Player, sub: Submission, compile_output: str | None = None) -> None:
        if p.left:
            return
        message = {
            "type": "verdict",
            "roomId": self.id,
            "submissionId": sub.id,
            "verdict": sub.verdict,
            "testsPassed": sub.tests_passed,
            "testsTotal": sub.tests_total,
        }
        self.send(p.user.id, with_compile_output(message, compile_output))

    # ------------------------------------------------------------------ running -> judging -> finished

    async def check_end(self) -> None:
        """Ends the race once nobody is still racing, or only one player hasn't forfeited."""
        if self.state != "running":
            return
        remaining = [p for p in self.players.values() if not p.forfeited]
        if len(remaining) <= 1 or all(p.solved for p in remaining):
            await self.end_race()

    async def end_race(self) -> None:
        if self.state != "running":
            return
        self.stop_timer()
        self.state = "judging"
        await self.store.set_match_state(self.id, "judging")
        self.broadcast_state()
        if not self.pending:
            return await self.finish()
        self.start_timer(self.config.judging_cap_ms, self.finish)

    async def finish(self) -> None:
        if self.state != "judging":
            return
        self.stop_timer()
        await self.drop_pending()
        ranking = self.current_ranking()
        result = await self.store.finish_match(self.id, self.problem.id, self.problem.estimated_difficulty, ranking)
        self.state = "finished"
        races.labels("finished").inc()
        solvers = [e for e in ranking if e.solved]
        winner = solvers[0].user_id if solvers else None
        log.info("race finished", extra={"fields": {"room": self.id, "players": len(ranking), "solvers": len(solvers), "winner": winner}})
        self.broadcast(
            {
                "type": "race_over",
                "roomId": self.id,
                "ranking": [
                    {
                        "playerId": e.user_id,
                        "rank": e.rank,
                        "solved": e.solved,
                        "solveTimeMs": e.solve_time_ms,
                        "adjustedTimeMs": e.adjusted_time_ms,
                        "testsPassed": e.tests_passed,
                        "forfeited": e.forfeited,
                    }
                    for e in ranking
                ],
                "ratingDeltas": result.rating_deltas,
                "achievements": result.achievements,
                "avatars": {user_id: [{"code": c, "name": avatar_name(c)} for c in codes] for user_id, codes in result.avatars.items()},
            }
        )
        self.broadcast_state()
        self.close()

    async def drop_pending(self) -> None:
        if not self.pending:
            return
        for sub, p in self.pending.values():
            sub.verdict = "dropped"
            self.send_verdict(p, sub)
        self.pending.clear()
        await self.store.drop_pending(self.id)

    async def abort(self, reason: str) -> None:
        """Never raises: it is also the way out after a failure."""
        if self.is_closed:
            return
        log.warning("aborting room", extra={"fields": {"room": self.id, "reason": reason}})
        self.stop_timer()
        self.state = "aborted"
        races.labels("aborted").inc()
        self.pending.clear()
        try:
            await self.store.set_match_state(self.id, "aborted")
            await self.store.drop_pending(self.id)
        except Exception:
            log.exception("could not record the abort; the cleanup at the next start will", extra={"fields": {"room": self.id}})
        self.broadcast_state()
        self.close()

    def close(self) -> None:
        for p in self.players.values():
            p.stop_grace()
            if not p.left:
                self.manager.player_removed(p.user.id, self)
        for user_id in self.spectators:
            self.manager.spectator_removed(user_id, self)
        self.manager.closed(self)

    # ------------------------------------------------------------------ messages

    def current_ranking(self) -> list[RankEntry]:
        players = [RankInput(p.user.id, p.forfeited, p.subs) for p in self.players.values()]
        return rank_players(players, self.starts_at or 0, self.config.penalty_ms)

    def send(self, user_id: str, message: Message) -> None:
        self.manager.send(user_id, message)

    def reject(self, user_id: str, code: str, message: str, re: str) -> None:
        self.manager.reject(user_id, code, message, re)

    def broadcast(self, message: Message) -> None:
        for user_id in [*(p.user.id for p in self.players.values() if not p.left), *self.spectators]:
            self.send(user_id, message)

    def broadcast_state(self) -> None:
        self.broadcast(
            {
                "type": "room_state",
                "roomId": self.id,
                "roomCode": self.code,
                "state": self.state,
                "players": [
                    {
                        "id": p.user.id,
                        "username": p.user.username,
                        "avatar": p.avatar,
                        "ready": p.ready,
                        "connected": p.connected,
                        "forfeited": p.forfeited,
                    }
                    for p in self.players.values()
                ],
                "spectators": len(self.spectators),
                "startsAt": self.starts_at,
                "endsAt": self.ends_at,
                "serverNow": self.clock.now(),
            }
        )

    def problem_message(self, problem: RaceProblem) -> Message:
        return {
            "type": "problem",
            "roomId": self.id,
            "problemId": problem.id,
            "title": problem.title,
            "statementMd": problem.statement_md,
            "samples": problem.samples,
            "limits": problem.limits,
            "difficultyBand": problem.band,
        }

    def progress_message(self, p: Player, entry: RankEntry, total: int | None) -> Message:
        return {"type": "progress", "roomId": self.id, "playerId": p.user.id, "testsPassed": entry.tests_passed, "testsTotal": total, "attempts": len(p.subs)}

    def solved_message(self, entry: RankEntry) -> Message:
        return {
            "type": "solved",
            "roomId": self.id,
            "playerId": entry.user_id,
            "solveTimeMs": entry.solve_time_ms,
            "adjustedTimeMs": entry.adjusted_time_ms,
            "provisionalRank": entry.rank,
        }


def with_compile_output(message: Message, output: str | None) -> Message:
    return message if output is None else message | {"compileOutput": output}
