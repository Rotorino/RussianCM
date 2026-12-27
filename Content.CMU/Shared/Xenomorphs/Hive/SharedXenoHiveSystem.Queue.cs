using Content.Shared._RMC14.Xenonids;
using Robust.Shared.GameObjects;
using Robust.Shared.Player;

namespace Content.Shared._RMC14.Xenonids.Hive;

public abstract partial class SharedXenoHiveSystem
{
    // Insurgency disables free larva grants and direct joins. Only completed bursts feed its queue.
    public void CMUBankBurst(Entity<HiveComponent> hive) =>
        SetHiveBurrowedLarva(hive, hive.Comp.BurrowedLarva + 1);

    public bool CMUHasQueueSpawn(Entity<HiveComponent> hive) =>
        hive.Comp.BurrowedLarva > 0 && TryGetBurrowedLarvaSpawnPosition(hive, out _);

    public bool CMUJoinQueuedLarva(Entity<HiveComponent> hive, ICommonSession session)
    {
        if (hive.Comp.BurrowedLarva <= 0 || !JoinBurrowedLarva(hive, session, ignorePoolGate: true))
            return false;

        if (!hive.Comp.BurrowedLarvaEnabled)
            SetHiveBurrowedLarva(hive, hive.Comp.BurrowedLarva - 1);
        return true;
    }

    /// <summary>
    /// Empty setup hives are not playable factions. Keep a hive available while it has living
    /// members, or banked larvae with a spawn point, so temporary lack of larvae does not hide it.
    /// </summary>
    public bool CMUIsHiveActive(Entity<HiveComponent> hive)
    {
        if (CMUHasQueueSpawn(hive))
            return true;

        var members = EntityQueryEnumerator<XenoComponent, HiveMemberComponent>();
        while (members.MoveNext(out var uid, out _, out var member))
        {
            if (member.Hive == hive.Owner && !_mobState.IsDead(uid) &&
                !TerminatingOrDeleted(uid) && !EntityManager.IsQueuedForDeletion(uid))
                return true;
        }

        return false;
    }
}
