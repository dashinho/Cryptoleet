"""Routes connections, messages and judge results to rooms, and keeps the rule that a user is a
player in at most one active room. One process holds every room in memory."""
import asyncio
import json
import random
import secrets
import uuid
from collections import Counter
from collections.abc import Callable
from typing import NamedTuple

from races.engine.clock import Clock
from races.engine.ports import GameConfig, Judge, JudgeResult, Message, Socket, Store, User
from races.engine.room import Job, Room
from races.metrics import judge_turnaround

ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # without I, O, 0 and 1


class QueuedJob(NamedTuple):
    job: Job
    room: Room
    queued_at: int


class RoomManager:
    def __init__(self, config: GameConfig, store: Store, judge: Judge, clock: Clock, random: Callable[[], float] = random.random):
        self.config, self.store, self.judge, self.clock, self.random = config, store, judge, clock, random
        self.rooms: dict[str, Room] = {}
        self.by_code: dict[str, Room] = {}
        self.player_room: dict[str, Room] = {}
        self.spectator_room: dict[str, Room] = {}
        self.sockets: dict[str, Socket] = {}
        self.jobs: dict[str, QueuedJob] = {}
        judge.on_result = self.on_judge_result

    # ------------------------------------------------------------------ connections

    def connect(self, user: User, socket: Socket) -> None:
        previous = self.sockets.get(user.id)
        self.sockets[user.id] = socket
        if previous and previous is not socket:
            previous.close(4000, "replaced by a newer connection")  # one connection per user
        self.send(user.id, {"type": "hello", "user": user._asdict(), "languages": self.config.languages, "serverNow": self.clock.now()})
        if room := self.player_room.get(user.id):
            room.run(lambda: room.reconnected(user.id))

    def disconnect(self, user: User, socket: Socket) -> None:
        if self.sockets.get(user.id) is not socket:
            return  # an older, replaced connection
        del self.sockets[user.id]
        if room := self.player_room.get(user.id):
            room.run(lambda: room.disconnected(user.id))
        if watching := self.spectator_room.get(user.id):
            watching.run(lambda: watching.remove_spectator(user.id))

    def send(self, user_id: str, message: Message) -> None:
        socket = self.sockets.get(user_id)
        if socket and socket.is_open:
            socket.send(json.dumps(message, separators=(",", ":")))

    def reject(self, user_id: str, code: str, message: str, re: str) -> None:
        self.send(user_id, {"type": "error", "code": code, "message": message, "re": re})

    # ------------------------------------------------------------------ messages

    def handle(self, user: User, msg: Message, at: int) -> None:
        """`at` is when the message arrived: Submit times are taken there, not after waiting."""
        kind = msg["type"]
        if kind == "create":
            return self.create(user)
        if kind in ("join", "spectate"):
            return self.enter(user, kind, msg["roomCode"])
        room = self.player_room.get(user.id)
        if kind == "leave" and not room:
            watching = self.spectator_room.get(user.id)
            if watching and watching.id == msg["roomId"]:
                return watching.run(lambda: watching.remove_spectator(user.id))
        if not room or room.id != msg["roomId"]:
            return self.reject(user.id, "not_in_room", "you are not a player in that room", kind)
        events = {
            "ready": lambda: room.set_ready(user, msg["ready"]),
            "run": lambda: room.run_samples(user, msg["lang"], msg["code"], at),
            "submit": lambda: room.submit(user, msg["lang"], msg["code"], at),
            "leave": lambda: room.leave(user),
        }
        room.run(events[kind])

    def create(self, user: User) -> None:
        if user.id in self.player_room:
            return self.reject(user.id, "already_in_room", "leave your current room first", "create")
        self.stop_spectating(user.id)
        room = Room(self, str(uuid.uuid4()), self.new_code())
        self.rooms[room.id] = self.by_code[room.code] = room
        self.player_room[user.id] = room  # reserved now, so a second create can't slip in
        room.run(lambda: room.open(user))

    def enter(self, user: User, how: str, code: str) -> None:
        room = self.by_code.get(code)
        if not room or room.is_closed:
            return self.reject(user.id, "room_not_found", f"no open room {code}", how)
        if user.id in self.player_room:
            return self.reject(user.id, "already_in_room", "leave your current room first", how)
        self.stop_spectating(user.id)
        if how == "join":
            self.player_room[user.id] = room  # reserved; the room releases it if it refuses
            room.run(lambda: room.join(user))
        else:
            self.spectator_room[user.id] = room
            room.run(lambda: room.spectate(user))

    def stop_spectating(self, user_id: str) -> None:
        if watching := self.spectator_room.pop(user_id, None):
            watching.run(lambda: watching.remove_spectator(user_id))

    def new_code(self) -> str:
        while True:
            code = "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(6))
            if code not in self.by_code:
                return code

    # ------------------------------------------------------------------ called by rooms

    def track(self, job: Job, room: Room) -> None:
        self.jobs[job.id] = QueuedJob(job, room, self.clock.now())

    def player_removed(self, user_id: str, room: Room) -> None:
        """The user is no longer a player there and may create or join another room."""
        if self.player_room.get(user_id) is room:
            del self.player_room[user_id]

    def spectator_removed(self, user_id: str, room: Room) -> None:
        if self.spectator_room.get(user_id) is room:
            del self.spectator_room[user_id]

    def closed(self, room: Room) -> None:
        self.rooms.pop(room.id, None)
        self.by_code.pop(room.code, None)
        self.jobs = {job_id: queued for job_id, queued in self.jobs.items() if queued.room is not room}

    # ------------------------------------------------------------------ judge, lifecycle, metrics

    def on_judge_result(self, result: JudgeResult) -> None:
        queued = self.jobs.pop(result.id, None)
        if not queued:
            return  # from before a restart, or for a room that has closed
        judge_turnaround.labels(queued.job.kind).observe((self.clock.now() - queued.queued_at) / 1000)
        queued.room.run(lambda: queued.room.on_judge_result(queued.job, result))

    async def idle(self) -> None:
        """Returns when every room has handled every queued event."""
        while busy := [room for room in self.rooms.values() if room.busy]:
            await asyncio.gather(*(room.idle() for room in busy))

    async def shutdown(self) -> None:
        """Aborts every open room, so players are told instead of left waiting."""
        for room in list(self.rooms.values()):
            room.run(lambda room=room: room.abort("server shutting down"))
        await self.idle()
        for socket in list(self.sockets.values()):
            socket.close(1001, "server shutting down")

    def room_states(self) -> Counter[str]:
        return Counter(room.state for room in self.rooms.values())
