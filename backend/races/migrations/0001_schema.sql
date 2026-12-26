-- The tables as the Drizzle migrations (packages/db/drizzle) created them.
CREATE TYPE "public"."match_state" AS ENUM('lobby', 'countdown', 'running', 'judging', 'finished', 'aborted');
CREATE TYPE "public"."verdict" AS ENUM('pending', 'AC', 'WA', 'TLE', 'MLE', 'RE', 'CE', 'dropped');
CREATE TABLE "match_players" (
	"match_id" uuid NOT NULL,
	"user_id" uuid NOT NULL,
	"forfeited" boolean DEFAULT false NOT NULL,
	"final_rank" integer,
	"solved" boolean DEFAULT false NOT NULL,
	"solve_time_ms" integer,
	"rejected_count" integer DEFAULT 0 NOT NULL,
	"adjusted_time_ms" integer,
	"best_tests_passed" integer DEFAULT 0 NOT NULL,
	"rating_before" integer,
	"rating_after" integer,
	CONSTRAINT "match_players_match_id_user_id_pk" PRIMARY KEY("match_id","user_id")
);
CREATE TABLE "matches" (
	"id" uuid PRIMARY KEY NOT NULL,
	"code" text NOT NULL,
	"state" "match_state" DEFAULT 'lobby' NOT NULL,
	"state_changed_at" timestamp with time zone DEFAULT now() NOT NULL,
	"created_by" uuid NOT NULL,
	"problem_id" uuid,
	"duration_s" integer NOT NULL,
	"starts_at" timestamp with time zone,
	"ends_at" timestamp with time zone,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "matches_code_unique" UNIQUE("code")
);
CREATE TABLE "submissions" (
	"id" uuid PRIMARY KEY NOT NULL,
	"match_id" uuid NOT NULL,
	"user_id" uuid NOT NULL,
	"lang" text NOT NULL,
	"code" text NOT NULL,
	"received_at" timestamp with time zone NOT NULL,
	"verdict" "verdict" DEFAULT 'pending' NOT NULL,
	"tests_passed" integer,
	"tests_total" integer,
	"judged_at" timestamp with time zone,
	CONSTRAINT "submissions_code_size" CHECK (octet_length("submissions"."code") <= 65536),
	CONSTRAINT "submissions_tests_range" CHECK ("submissions"."tests_passed" IS NULL OR "submissions"."tests_passed" <= "submissions"."tests_total")
);
ALTER TABLE "match_players" ADD CONSTRAINT "match_players_match_id_matches_id_fk" FOREIGN KEY ("match_id") REFERENCES "public"."matches"("id") ON DELETE no action ON UPDATE no action;
ALTER TABLE "match_players" ADD CONSTRAINT "match_players_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE no action ON UPDATE no action;
ALTER TABLE "matches" ADD CONSTRAINT "matches_created_by_users_id_fk" FOREIGN KEY ("created_by") REFERENCES "public"."users"("id") ON DELETE no action ON UPDATE no action;
ALTER TABLE "matches" ADD CONSTRAINT "matches_problem_id_problems_id_fk" FOREIGN KEY ("problem_id") REFERENCES "public"."problems"("id") ON DELETE no action ON UPDATE no action;
ALTER TABLE "submissions" ADD CONSTRAINT "submissions_player_fk" FOREIGN KEY ("match_id","user_id") REFERENCES "public"."match_players"("match_id","user_id") ON DELETE no action ON UPDATE no action;
CREATE INDEX "match_players_user_idx" ON "match_players" USING btree ("user_id");
CREATE INDEX "matches_problem_idx" ON "matches" USING btree ("problem_id");
CREATE INDEX "matches_state_idx" ON "matches" USING btree ("state");
CREATE INDEX "submissions_match_received_idx" ON "submissions" USING btree ("match_id","received_at");
