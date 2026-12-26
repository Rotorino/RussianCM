using System;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace Content.Server.Database.Migrations.Postgres;

[DbContext(typeof(PostgresServerDbContext))]
[Migration("20261225234857_RuMCCommunityPolls")]
public sealed class RuMCCommunityPolls : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.CreateTable(
            name: "rumc_community_poll",
            columns: table => new
            {
                id = table.Column<Guid>(type: "uuid", nullable: false),
                question = table.Column<string>(type: "text", nullable: false),
                created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                ends_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_rumc_community_poll", x => x.id);
                table.CheckConstraint("CommunityPollTimes", "ends_at > created_at");
            });

        migrationBuilder.CreateTable(
            name: "rumc_community_poll_option",
            columns: table => new
            {
                poll_id = table.Column<Guid>(type: "uuid", nullable: false),
                option_id = table.Column<int>(type: "integer", nullable: false),
                text = table.Column<string>(type: "text", nullable: false)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_rumc_community_poll_option", x => new { x.poll_id, x.option_id });
                table.ForeignKey(
                    name: "FK_rumc_community_poll_option_rumc_community_poll_community_po~",
                    column: x => x.poll_id,
                    principalTable: "rumc_community_poll",
                    principalColumn: "id",
                    onDelete: ReferentialAction.Cascade);
            });

        migrationBuilder.CreateTable(
            name: "rumc_community_poll_vote",
            columns: table => new
            {
                poll_id = table.Column<Guid>(type: "uuid", nullable: false),
                user_id = table.Column<Guid>(type: "uuid", nullable: false),
                option_id = table.Column<int>(type: "integer", nullable: false),
                voted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_rumc_community_poll_vote", x => new { x.poll_id, x.user_id });
                table.ForeignKey(
                    name: "FK_rumc_community_poll_vote_player_player_id",
                    column: x => x.user_id,
                    principalTable: "player",
                    principalColumn: "user_id",
                    onDelete: ReferentialAction.Cascade);
                table.ForeignKey(
                    name: "FK_rumc_community_poll_vote_rumc_community_poll_option_communi~",
                    columns: x => new { x.poll_id, x.option_id },
                    principalTable: "rumc_community_poll_option",
                    principalColumns: new[] { "poll_id", "option_id" },
                    onDelete: ReferentialAction.Cascade);
            });

        migrationBuilder.CreateIndex(
            name: "IX_rumc_community_poll_ends_at",
            table: "rumc_community_poll",
            column: "ends_at");

        migrationBuilder.CreateIndex(
            name: "IX_rumc_community_poll_vote_poll_id_option_id",
            table: "rumc_community_poll_vote",
            columns: new[] { "poll_id", "option_id" });

        migrationBuilder.CreateIndex(
            name: "IX_rumc_community_poll_vote_user_id",
            table: "rumc_community_poll_vote",
            column: "user_id");
    }

    protected override void Down(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.DropTable(
            name: "rumc_community_poll_vote");

        migrationBuilder.DropTable(
            name: "rumc_community_poll_option");

        migrationBuilder.DropTable(
            name: "rumc_community_poll");
    }
}
