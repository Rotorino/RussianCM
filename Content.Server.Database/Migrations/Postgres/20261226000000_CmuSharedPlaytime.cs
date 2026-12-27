using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace Content.Server.Database.Migrations.Postgres;

// CMU14: keep recent credited UTC microsecond intervals separately from lifetime play_time totals.
[DbContext(typeof(PostgresServerDbContext))]
[Migration("20261226000000_CmuSharedPlaytime")]
public sealed class CmuSharedPlaytime : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.Sql("""
            CREATE TABLE cmu_tracker_coverage (
                account uuid NOT NULL,
                tracker text NOT NULL,
                covered int8multirange NOT NULL DEFAULT '{}',
                PRIMARY KEY (account, tracker)
            );
            CREATE TABLE cmu_playtime_receipt (
                batch uuid PRIMARY KEY,
                saved_at timestamptz NOT NULL DEFAULT now()
            );
            CREATE INDEX cmu_playtime_receipt_saved ON cmu_playtime_receipt (saved_at);

            CREATE FUNCTION cmu_credit_playtime(batch_id uuid, changes jsonb)
            RETURNS TABLE ("Player" uuid, "Tracker" text, "Total" interval)
            LANGUAGE plpgsql AS $$
            DECLARE
                change record;
                previous int8multirange;
                incoming int8multirange;
                recent int8multirange := int8multirange(int8range(
                    (extract(epoch FROM now() - interval '7 days') * 1000000)::bigint, NULL));
                earned bigint;
                imported interval;
                apply_batch boolean;
            BEGIN
                -- The same request can be retried after a lost acknowledgement, including staff corrections.
                INSERT INTO cmu_playtime_receipt (batch) VALUES (batch_id) ON CONFLICT DO NOTHING;
                apply_batch := FOUND;
                DELETE FROM cmu_playtime_receipt WHERE saved_at < now() - interval '7 days';

                -- Every writer takes tracker locks in the same order. The first insert also locks a new tracker.
                FOR change IN
                    SELECT * FROM jsonb_to_recordset(changes) AS c(
                        account uuid, tracker text, spans jsonb, adjustment bigint, aliases text[])
                    ORDER BY account, tracker
                LOOP
                    IF apply_batch THEN
                        INSERT INTO cmu_tracker_coverage (account, tracker)
                            VALUES (change.account, change.tracker) ON CONFLICT DO NOTHING;
                        SELECT covered INTO STRICT previous FROM cmu_tracker_coverage
                            WHERE account = change.account AND tracker = change.tracker FOR UPDATE;

                        SELECT coalesce(range_agg(int8range((v->>0)::bigint, (v->>1)::bigint)), '{}')
                            INTO incoming FROM jsonb_array_elements(change.spans) AS v;
                        SELECT coalesce(sum(upper(r) - lower(r)), 0) INTO earned
                            FROM unnest(incoming - previous) AS r;
                        UPDATE cmu_tracker_coverage SET covered = (previous + incoming) * recent
                            WHERE account = change.account AND tracker = change.tracker;

                        -- Two sessions can both load the same retired alias. Only move what is still in the DB.
                        imported := interval '0';
                        IF cardinality(change.aliases) > 0 THEN
                            SELECT coalesce(sum(time_spent), interval '0') INTO imported FROM play_time
                                WHERE player_id = change.account AND tracker = ANY(change.aliases);
                            UPDATE play_time SET time_spent = interval '0'
                                WHERE player_id = change.account AND tracker = ANY(change.aliases);
                        END IF;
                        INSERT INTO play_time (player_id, tracker, time_spent)
                            VALUES (change.account, change.tracker,
                                imported + (earned + change.adjustment) * interval '1 microsecond')
                        ON CONFLICT (player_id, tracker) DO UPDATE
                            SET time_spent = play_time.time_spent + excluded.time_spent;
                    END IF;

                    RETURN QUERY SELECT player_id, tracker::text, time_spent FROM play_time
                        WHERE player_id = change.account AND tracker = change.tracker;
                END LOOP;
            END;
            $$;
            """);
    }

    protected override void Down(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.Sql("""
            DROP FUNCTION cmu_credit_playtime(uuid, jsonb);
            DROP TABLE cmu_playtime_receipt;
            DROP TABLE cmu_tracker_coverage;
            """);
    }
}
