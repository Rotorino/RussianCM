using System.Linq;
using System.Threading.Tasks;
using Content.Server.Database;
using Robust.Shared.Player;

namespace Content.Server.Players.PlayTimeTracking;

public sealed partial class PlayTimeTrackingManager
{
    // Anchor monotonic game time to UTC once. Both servers measure actual eligible intervals,
    // including pauses for AFK, death, spectating, role changes and disconnection.
    private sealed class Journal(Guid user, long epochTicks)
    {
        public readonly Dictionary<string, CMUTrackerCredit> Pending = new();
        public readonly Dictionary<string, Guid> Latest = new();

        public CMUTrackerCredit For(string tracker)
        {
            if (!Pending.TryGetValue(tracker, out var entry))
                Pending[tracker] = entry = new CMUTrackerCredit(user, tracker);
            return entry;
        }

        public long Timestamp(TimeSpan time) => (epochTicks + time.Ticks) / TimeSpan.TicksPerMicrosecond;
    }

    private void CanonicalizeTrackers(HashSet<string> active)
    {
        if (active.Count == 0)
            return;
        var canonical = active.Select(GetCanonicalTracker).ToArray();
        active.Clear();
        active.UnionWith(canonical);
    }

    private sealed record Snapshot(ICommonSession Session, PlayTimeData Data, TimeSpan Local);
    private sealed class SaveBatch
    {
        public readonly Guid Id = Guid.NewGuid();
        public readonly List<CMUTrackerCredit> Changes = new();
        public readonly Dictionary<(Guid, string), Snapshot> Snapshots = new();
    }

    private readonly Queue<SaveBatch> _pendingCredits = new();
    private Task? _writingCredits;

    private Task SaveCredits(ICommonSession? only = null)
    {
        var batch = new SaveBatch();
        foreach (var (session, data) in _playTimeData)
        {
            if (only != null && session != only || data.Journal is not { } journal)
                continue;

            foreach (var (tracker, credit) in journal.Pending)
            {
                batch.Changes.Add(credit);
                batch.Snapshots.Add((credit.Account, tracker), new(session, data, data.TrackerTimes[tracker]));
                journal.Latest[tracker] = batch.Id;
            }
            journal.Pending.Clear();
            data.DbTrackersDirty.Clear();
        }
        if (batch.Changes.Count > 0)
            _pendingCredits.Enqueue(batch);
        if (_writingCredits is not { IsCompleted: false })
            _writingCredits = WriteCredits();
        return _writingCredits;
    }

    private async Task WriteCredits()
    {
        while (_pendingCredits.TryPeek(out var batch))
        {
            List<CMUTrackerTotal> totals;
            for (var attempt = 0; ; attempt++)
            {
                try
                {
                    totals = await _db.CreditPlaytime(batch.Id, batch.Changes);
                    break;
                }
                catch (Exception e)
                {
                    // Preserve the immutable batch, even for a disconnected player. Retrying the same
                    // receipt is safe if PostgreSQL committed before the connection dropped.
                    _sawmill.Error($"Playtime batch {batch.Id} failed: {e}");
                    if (attempt >= 2)
                        return;
                    await Task.Delay(250 * (attempt + 1));
                }
            }

            _pendingCredits.Dequeue();
            foreach (var total in totals)
            {
                var snapshot = batch.Snapshots[(total.Player, total.Tracker)];
                if (!_playTimeData.TryGetValue(snapshot.Session, out var data) || data != snapshot.Data ||
                    data.Journal!.Latest[total.Tracker] != batch.Id)
                    continue;

                // Keep time earned while the DB request was in flight. A newer queued snapshot
                // includes this batch and will reconcile the same tracker when it completes.
                data.TrackerTimes[total.Tracker] += total.Total - snapshot.Local;
                if (total.Total != snapshot.Local)
                    QueueSendTimers(snapshot.Session);
            }
        }
    }
}
