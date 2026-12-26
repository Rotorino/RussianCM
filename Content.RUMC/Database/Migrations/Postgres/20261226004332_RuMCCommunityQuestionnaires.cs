using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace Content.Server.Database.Migrations.Postgres;

[DbContext(typeof(PostgresServerDbContext))]
[Migration("20261226004332_RuMCCommunityQuestionnaires")]
public sealed class RuMCCommunityQuestionnaires : CommunityQuestionnaireMigration;
