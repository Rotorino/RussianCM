using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Storage;
using Robust.Shared.Network;

namespace Content.Server.Database;

/// <summary>One login's view of the data it can edit. Never shared with a reconnect.</summary>
public sealed class CMUPlayerWrites
{
    private readonly SemaphoreSlim _queue = new(1, 1);
    private readonly Dictionary<int, CMUSlotStamp> _slots = new();
    internal Dictionary<string, List<string>> ActionBars = new();
    internal List<string> Favorites = new();
    internal int Selected;

    // Queue before RunDbCommand dispatches to worker threads, keeping rapid local saves ordered.
    internal async Task Run(Func<Task> save, Action conflict)
    {
        await _queue.WaitAsync();
        try
        {
            await save();
        }
        catch (CMUStaleSaveException)
        {
            conflict();
        }
        finally
        {
            _queue.Release();
        }
    }

    internal void Loaded(Preference prefs, List<CMUSlotStamp> slots)
    {
        _slots.Clear();
        foreach (var slot in slots)
            _slots.Add(slot.Slot, slot);
        Selected = prefs.SelectedCharacterSlot;
        Favorites = new(prefs.ConstructionFavorites);
    }

    internal void Check(int slot, CMUSlotStamp? current)
    {
        if (_slots.GetValueOrDefault(slot) != current)
            throw new CMUStaleSaveException();
    }

    internal void Saved(int slot, CMUSlotStamp? stamp)
    {
        if (stamp == null)
            _slots.Remove(slot);
        else
            _slots[slot] = stamp;
    }
}

internal sealed class CMUStaleSaveException : Exception { }
internal sealed record CMUSlotStamp(int Slot, int ProfileId, long Version);

public abstract partial class ServerDbBase
{
    // The local semaphore alone cannot order two processes. Take the same transaction-scoped
    // lock before the first read, including when a player has no preference or profile row yet.
    internal static async Task LockAccount(ServerDbContext db, Guid account)
    {
        if (db is PostgresServerDbContext)
            await db.Database.ExecuteSqlInterpolatedAsync(
                $"SELECT pg_advisory_xact_lock(hashtextextended({account}::text, 14001))");
    }

    private static async Task<IDbContextTransaction?> BeginAccount(ServerDbContext db, NetUserId account)
    {
        if (db is not PostgresServerDbContext)
            return null;
        var transaction = await db.Database.BeginTransactionAsync();
        await LockAccount(db, account.UserId);
        return transaction;
    }

    internal static Task<List<CMUSlotStamp>> ReadStamps(ServerDbContext db, Guid account, int? slot = null)
    {
        // Include the primary key so a delete and recreation of the same slot also conflicts.
        return db.Database.SqlQuery<CMUSlotStamp>($"""
            SELECT p.slot AS "Slot", p.profile_id, p.xmin::text::bigint AS "Version"
            FROM profile p JOIN preference u USING (preference_id)
            WHERE u.user_id = {account} AND ({slot}::integer IS NULL OR p.slot = {slot})
            """).ToListAsync();
    }

    internal static async Task CheckSlot(ServerDbContext db, NetUserId user, int slot, CMUPlayerWrites? writes)
    {
        if (db is PostgresServerDbContext && writes != null)
            writes.Check(slot, (await ReadStamps(db, user.UserId, slot)).SingleOrDefault());
    }

    internal static async Task<CMUSlotStamp> StampSlot(ServerDbContext db, Guid user, int slot)
    {
        // A loadout-only edit can change child rows without touching the profile. Advance xmin too.
        await db.Database.ExecuteSqlInterpolatedAsync($"""
            UPDATE profile p SET slot = p.slot FROM preference u
            WHERE p.preference_id = u.preference_id AND u.user_id = {user} AND p.slot = {slot}
            """);
        return (await ReadStamps(db, user, slot)).Single();
    }

    internal static List<string> MergeFavorites(List<string> stored, List<string> previous, List<string> requested)
    {
        // Only apply this client's additions and removals. Preserve changes it has never seen.
        return stored.Except(previous.Except(requested)).Union(requested.Except(previous)).ToList();
    }

    internal static void CheckActionBar(CMUPlayerWrites writes, string id, List<string>? stored)
    {
        if (writes.ActionBars.TryGetValue(id, out var expected)
            ? stored == null || !expected.SequenceEqual(stored)
            : stored != null)
            throw new CMUStaleSaveException();
    }
}
