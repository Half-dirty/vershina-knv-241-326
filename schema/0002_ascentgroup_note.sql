BEGIN;
--
-- Add field note to ascentgroup
--
ALTER TABLE "public"."club_ascentgroup" ADD COLUMN "note" text NULL;
COMMIT;
