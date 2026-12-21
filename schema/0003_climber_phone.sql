BEGIN;
--
-- Add field phone to climber
--
ALTER TABLE "public"."club_climber" ADD COLUMN "phone" varchar(30) NULL;
COMMIT;
