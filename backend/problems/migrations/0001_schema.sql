-- The tables as the Drizzle migrations (packages/db/drizzle) created them.
CREATE TYPE "public"."problem_status" AS ENUM('validating', 'rejected', 'pending_review', 'approved', 'retired');
CREATE TYPE "public"."program_kind" AS ENUM('reference', 'brute_force', 'test_generator', 'validator');
CREATE TYPE "public"."test_kind" AS ENUM('sample', 'hidden');
CREATE TABLE "generation_batches" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"model" text NOT NULL,
	"prompt_version" text NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE "problem_programs" (
	"problem_id" uuid NOT NULL,
	"kind" "program_kind" NOT NULL,
	"lang" text NOT NULL,
	"source" text NOT NULL,
	CONSTRAINT "problem_programs_problem_id_kind_pk" PRIMARY KEY("problem_id","kind")
);
CREATE TABLE "problem_ratings" (
	"problem_id" uuid PRIMARY KEY NOT NULL,
	"rating" integer NOT NULL,
	"games_played" integer DEFAULT 0 NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE "problems" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"batch_id" uuid NOT NULL,
	"generation_seed" bigint NOT NULL,
	"status" "problem_status" DEFAULT 'validating' NOT NULL,
	"failed_gate" smallint,
	"failure_note" text,
	"title" text NOT NULL,
	"statement_md" text NOT NULL,
	"tags" text[] DEFAULT '{}'::text[] NOT NULL,
	"time_limit_ms" integer NOT NULL,
	"memory_limit_mb" integer NOT NULL,
	"estimated_difficulty" integer NOT NULL,
	"difficulty_note" text,
	"reviewed_by" text,
	"reviewed_at" timestamp with time zone,
	"review_note" text,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "problems_failed_gate_range" CHECK ("problems"."failed_gate" IS NULL OR "problems"."failed_gate" BETWEEN 1 AND 6)
);
CREATE TABLE "test_cases" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"problem_id" uuid NOT NULL,
	"kind" "test_kind" NOT NULL,
	"ordinal" integer NOT NULL,
	"input_path" text NOT NULL,
	"output_path" text NOT NULL,
	"input_sha256" text NOT NULL,
	"output_sha256" text NOT NULL,
	"gen_seed" bigint,
	"gen_size" integer
);
ALTER TABLE "problem_programs" ADD CONSTRAINT "problem_programs_problem_id_problems_id_fk" FOREIGN KEY ("problem_id") REFERENCES "public"."problems"("id") ON DELETE no action ON UPDATE no action;
ALTER TABLE "problem_ratings" ADD CONSTRAINT "problem_ratings_problem_id_problems_id_fk" FOREIGN KEY ("problem_id") REFERENCES "public"."problems"("id") ON DELETE no action ON UPDATE no action;
ALTER TABLE "problems" ADD CONSTRAINT "problems_batch_id_generation_batches_id_fk" FOREIGN KEY ("batch_id") REFERENCES "public"."generation_batches"("id") ON DELETE no action ON UPDATE no action;
ALTER TABLE "test_cases" ADD CONSTRAINT "test_cases_problem_id_problems_id_fk" FOREIGN KEY ("problem_id") REFERENCES "public"."problems"("id") ON DELETE no action ON UPDATE no action;
CREATE INDEX "problems_status_idx" ON "problems" USING btree ("status");
CREATE UNIQUE INDEX "test_cases_problem_kind_ordinal" ON "test_cases" USING btree ("problem_id","kind","ordinal");
