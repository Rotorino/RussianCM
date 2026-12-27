using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace Content.Server.Database.Migrations.Sqlite;

[DbContext(typeof(SqliteServerDbContext))]
[Migration("20261226004329_RuMCCommunityQuestionnaires")]
public sealed class RuMCCommunityQuestionnaires : CommunityQuestionnaireMigration;
