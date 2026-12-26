using Microsoft.EntityFrameworkCore.Migrations;

namespace Content.Server.Database.Migrations;

/// <summary>Copy the original single-choice ballots before retiring the two legacy tables.</summary>
public abstract class CommunityQuestionnaireMigration : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        var pg = ActiveProvider == "Npgsql.EntityFrameworkCore.PostgreSQL";
        var id = pg ? "uuid" : "TEXT";
        var date = pg ? "timestamp with time zone" : "TEXT";
        var optionFk = pg ? "FK_rumc_poll_option_rumc_poll_question_community_poll_question~"
            : "FK_rumc_poll_option_rumc_poll_question_community_poll_question_temp_id";
        var selectionFk = pg ? "FK_rumc_poll_selection_rumc_poll_option_poll_id_question_id_op~"
            : "FK_rumc_poll_selection_rumc_poll_option_poll_id_question_id_option_id";

        migrationBuilder.Sql($"""
            CREATE TABLE rumc_poll_question (
                poll_id {id} NOT NULL,
                question_id INTEGER NOT NULL,
                prompt TEXT NOT NULL,
                kind INTEGER NOT NULL,
                CONSTRAINT "PK_rumc_poll_question" PRIMARY KEY (poll_id, question_id),
                CONSTRAINT "FK_rumc_poll_question_rumc_community_poll_community_poll_id"
                    FOREIGN KEY (poll_id) REFERENCES rumc_community_poll(id) ON DELETE CASCADE
            );
            CREATE TABLE rumc_poll_option (
                poll_id {id} NOT NULL,
                question_id INTEGER NOT NULL,
                option_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                CONSTRAINT "PK_rumc_poll_option" PRIMARY KEY (poll_id, question_id, option_id),
                CONSTRAINT "{optionFk}" FOREIGN KEY (poll_id, question_id)
                    REFERENCES rumc_poll_question(poll_id, question_id) ON DELETE CASCADE
            );
            CREATE TABLE rumc_poll_ballot (
                poll_id {id} NOT NULL,
                user_id {id} NOT NULL,
                voted_at {date} NOT NULL,
                CONSTRAINT "PK_rumc_poll_ballot" PRIMARY KEY (poll_id, user_id),
                CONSTRAINT "FK_rumc_poll_ballot_player_player_id"
                    FOREIGN KEY (user_id) REFERENCES player(user_id) ON DELETE CASCADE,
                CONSTRAINT "FK_rumc_poll_ballot_rumc_community_poll_community_poll_id"
                    FOREIGN KEY (poll_id) REFERENCES rumc_community_poll(id) ON DELETE CASCADE
            );
            CREATE INDEX "IX_rumc_poll_ballot_user_id" ON rumc_poll_ballot(user_id);
            CREATE TABLE rumc_poll_selection (
                poll_id {id} NOT NULL,
                user_id {id} NOT NULL,
                question_id INTEGER NOT NULL,
                option_id INTEGER NOT NULL,
                CONSTRAINT "PK_rumc_poll_selection" PRIMARY KEY (poll_id, user_id, question_id, option_id),
                CONSTRAINT "FK_rumc_poll_selection_rumc_poll_ballot_poll_id_user_id"
                    FOREIGN KEY (poll_id, user_id) REFERENCES rumc_poll_ballot(poll_id, user_id) ON DELETE CASCADE,
                CONSTRAINT "{selectionFk}" FOREIGN KEY (poll_id, question_id, option_id)
                    REFERENCES rumc_poll_option(poll_id, question_id, option_id) ON DELETE CASCADE
            );
            CREATE INDEX "IX_rumc_poll_selection_poll_id_question_id_option_id"
                ON rumc_poll_selection(poll_id, question_id, option_id);
            CREATE TABLE rumc_poll_text (
                poll_id {id} NOT NULL,
                user_id {id} NOT NULL,
                question_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                CONSTRAINT "PK_rumc_poll_text" PRIMARY KEY (poll_id, user_id, question_id),
                CONSTRAINT "FK_rumc_poll_text_rumc_poll_ballot_poll_id_user_id"
                    FOREIGN KEY (poll_id, user_id) REFERENCES rumc_poll_ballot(poll_id, user_id) ON DELETE CASCADE,
                CONSTRAINT "FK_rumc_poll_text_rumc_poll_question_poll_id_question_id"
                    FOREIGN KEY (poll_id, question_id) REFERENCES rumc_poll_question(poll_id, question_id) ON DELETE CASCADE
            );
            CREATE INDEX "IX_rumc_poll_text_poll_id_question_id" ON rumc_poll_text(poll_id, question_id);

            INSERT INTO rumc_poll_question SELECT id, 1, question, 0 FROM rumc_community_poll;
            INSERT INTO rumc_poll_option SELECT poll_id, 1, option_id, text FROM rumc_community_poll_option;
            INSERT INTO rumc_poll_ballot SELECT poll_id, user_id, voted_at FROM rumc_community_poll_vote;
            INSERT INTO rumc_poll_selection SELECT poll_id, user_id, 1, option_id FROM rumc_community_poll_vote;
            DROP TABLE rumc_community_poll_vote;
            DROP TABLE rumc_community_poll_option;
            """);
    }

    protected override void Down(MigrationBuilder migrationBuilder)
    {
        // The old schema cannot represent questionnaires or free-form responses.
        throw new System.NotSupportedException("Restore the pre-questionnaire backup to avoid losing poll answers.");
    }
}
