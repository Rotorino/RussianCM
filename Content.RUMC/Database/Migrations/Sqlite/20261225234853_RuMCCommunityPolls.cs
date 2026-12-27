using System;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace Content.Server.Database.Migrations.Sqlite;

[DbContext(typeof(SqliteServerDbContext))]
[Migration("20261225234853_RuMCCommunityPolls")]
public sealed class RuMCCommunityPolls : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.CreateTable(
            name: "rumc_community_poll",
            columns: table => new
            {
                id = table.Column<Guid>(type: "TEXT", nullable: false),
                question = table.Column<string>(type: "TEXT", nullable: false),
                created_at = table.Column<DateTime>(type: "TEXT", nullable: false),
                ends_at = table.Column<DateTime>(type: "TEXT", nullable: false)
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
                poll_id = table.Column<Guid>(type: "TEXT", nullable: false),
                option_id = table.Column<int>(type: "INTEGER", nullable: false),
                text = table.Column<string>(type: "TEXT", nullable: false)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_rumc_community_poll_option", x => new { x.poll_id, x.option_id });
                table.ForeignKey(
                    name: "FK_rumc_community_poll_option_rumc_community_poll_community_poll_id",
                    column: x => x.poll_id,
                    principalTable: "rumc_community_poll",
                    principalColumn: "id",
                    onDelete: ReferentialAction.Cascade);
            });

        migrationBuilder.CreateTable(
            name: "rumc_community_poll_vote",
            columns: table => new
            {
                poll_id = table.Column<Guid>(type: "TEXT", nullable: false),
                user_id = table.Column<Guid>(type: "TEXT", nullable: false),
                option_id = table.Column<int>(type: "INTEGER", nullable: false),
                voted_at = table.Column<DateTime>(type: "TEXT", nullable: false)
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
                    name: "FK_rumc_community_poll_vote_rumc_community_poll_option_community_poll_option_poll_id_community_poll_option_option_id",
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
