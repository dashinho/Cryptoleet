-- Deletes the accounts made by race.mjs, and the races only they played. Run with
-- `npm run cleanup` (cleanup.mjs). Everything happens in one transaction: if any step fails,
-- nothing is deleted.
--
-- A test account is recognised by two things race.mjs always does and a real player has no
-- reason to do:
--   * its username is e2e_<name>_<4 random characters>, e.g. e2e_alice_k3x9;
--   * its email is that username @example.com, a domain reserved for examples (RFC 2606),
--     so it is never a real person's address.
-- A match is deleted only if a test account created it and every player in it is a test
-- account, so no real player ever loses a race from their history.
begin;

create temp table test_users on commit drop as
  select id from users
  where username ~ '^e2e_[a-z]+_[a-z0-9]{4}$'
    and email = username || '@example.com';

create temp table test_matches on commit drop as
  select m.id from matches m
  where m.created_by in (select id from test_users)
    and not exists (
      select 1 from match_players mp
      where mp.match_id = m.id and mp.user_id not in (select id from test_users)
    );

-- Children first, because of the foreign keys.
delete from user_achievements where match_id in (select id from test_matches);
delete from submissions where match_id in (select id from test_matches);
delete from match_players where match_id in (select id from test_matches);
delete from matches where id in (select id from test_matches);

-- A test account that is still in a kept match (one with a real player) is kept too.
delete from test_users t
where exists (select 1 from match_players where user_id = t.id)
   or exists (select 1 from matches where created_by = t.id);

select username from users where id in (select id from test_users) order by username;

delete from user_achievements where user_id in (select id from test_users);
delete from player_ratings where user_id in (select id from test_users);
-- sessions and user_avatars rows go with the user (on delete cascade).
delete from users where id in (select id from test_users);

commit;
