using System;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace Content.Server.Database.Migrations.Sqlite;

[DbContext(typeof(SqliteServerDbContext))]
[Migration("20261226073000_RuMCPollPrivacy")]
public sealed class RuMCPollPrivacy : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.AddColumn<Guid>("creator_id", "rumc_community_poll", "TEXT", nullable: true);
        migrationBuilder.AddColumn<Guid>("operation_id", "rumc_community_poll", "TEXT", nullable: true);
        migrationBuilder.CreateIndex("IX_poll_publication", "rumc_community_poll",
            new[] { "creator_id", "operation_id" }, unique: true);
        migrationBuilder.AddColumn<Guid>("sort_key", "rumc_poll_text", "TEXT", nullable: false, defaultValue: Guid.Empty);
        migrationBuilder.Sql("UPDATE rumc_poll_text SET sort_key = upper(hex(randomblob(16)));");
        migrationBuilder.CreateIndex("IX_poll_text_order", "rumc_poll_text", new[] { "poll_id", "question_id", "sort_key" });
    }

    protected override void Down(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.DropIndex("IX_poll_publication", "rumc_community_poll");
        migrationBuilder.DropIndex("IX_poll_text_order", "rumc_poll_text");
        migrationBuilder.Sql("ALTER TABLE rumc_poll_text DROP COLUMN sort_key;");
        migrationBuilder.Sql("ALTER TABLE rumc_community_poll DROP COLUMN operation_id;");
        migrationBuilder.Sql("ALTER TABLE rumc_community_poll DROP COLUMN creator_id;");
    }
}
