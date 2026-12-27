using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;

namespace Content.Server.Database;

public sealed class CMUTrackerCredit(Guid account, string tracker)
{
    public Guid Account { get; } = account;
    public string Tracker { get; } = tracker;
    public List<long[]> Spans { get; } = new();
    public List<string> Aliases { get; } = new();
    public long Adjustment { get; set; }

    public void Record(long start, long end)
    {
        if (end <= start)
            return;
        if (Spans.Count > 0 && Spans[^1][1] == start)
            Spans[^1][1] = end;
        else
            Spans.Add([start, end]);
    }
}

public sealed record CMUTrackerTotal(Guid Player, string Tracker, TimeSpan Total);

public partial interface IServerDbManager
{
    bool UsesSharedPlaytime { get; }
    Task<List<CMUTrackerTotal>> CreditPlaytime(Guid batch, IReadOnlyList<CMUTrackerCredit> credits);
}

public sealed partial class ServerDbManager
{
    public bool UsesSharedPlaytime => _db is ServerDbPostgres;

    public Task<List<CMUTrackerTotal>> CreditPlaytime(Guid batch, IReadOnlyList<CMUTrackerCredit> credits)
    {
        DbWriteOpsMetric.Inc();
        return RunDbCommand(() => _db.CreditPlaytime(batch, credits));
    }
}

public abstract partial class ServerDbBase
{
    public async Task<List<CMUTrackerTotal>> CreditPlaytime(Guid batch, IReadOnlyList<CMUTrackerCredit> credits)
    {
        await using var db = await GetDb();
        return await CreditPlaytime(db.DbContext, batch, credits);
    }

    internal static Task<List<CMUTrackerTotal>> CreditPlaytime(ServerDbContext context, Guid batch,
        IReadOnlyList<CMUTrackerCredit> credits)
    {
        var json = JsonSerializer.Serialize(credits, JsonSerializerOptions.Web);
        return context.Database.SqlQuery<CMUTrackerTotal>(
            $"SELECT * FROM cmu_credit_playtime({batch}, CAST({json} AS jsonb))").ToListAsync();
    }
}
