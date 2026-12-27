using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;

namespace Content.Server.Database;

public partial interface IServerDbManager
{
    Task<(DateTime First, DateTime Last)?> GetCMUReplayBounds(int round, CancellationToken token);
}

public sealed partial class ServerDbManager
{
    public Task<(DateTime First, DateTime Last)?> GetCMUReplayBounds(int round, CancellationToken token)
    {
        DbReadOpsMetric.Inc();
        return RunDbCommand(() => _db.GetCMUReplayBounds(round, token));
    }
}

public abstract partial class ServerDbBase
{
    public async Task<(DateTime First, DateTime Last)?> GetCMUReplayBounds(int round, CancellationToken token)
    {
        await using var db = await GetDb(token);
        // Keep the group by round. PostgreSQL can otherwise walk the global date index
        // from either end to find the first matching log, even for a single MIN or MAX.
        var bounds = await db.DbContext.AdminLog
            .Where(log => log.RoundId == round)
            .GroupBy(log => log.RoundId)
            .Select(group => new { First = group.Min(log => log.Date), Last = group.Max(log => log.Date) })
            .SingleOrDefaultAsync(token);

        if (bounds == null)
            return null;

        return (NormalizeDatabaseTime(bounds.First), NormalizeDatabaseTime(bounds.Last));
    }
}
