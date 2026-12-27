using Content.Shared._RMC14.Xenonids;
using Content.Shared._RMC14.Xenonids.Hive;
using Content.Shared._RMC14.Xenonids.Parasite;
using Content.Shared.CCVar;
using Content.Shared.Mind.Components;
using Content.Shared.Mobs;

namespace Content.Server._RMC14.Xenonids.JoinXeno;

public sealed partial class LarvaQueueSystem
{
    private void InitializeCMULarvaLimit()
    {
        SubscribeLocalEvent<XenoComponent, CMULarvaBurstEvent>(OnCMUBurst);
        SubscribeLocalEvent<HiveMemberComponent, MobStateChangedEvent>(OnCMUXenoStateChanged);
    }

    public bool CMUAtLimit(EntityUid hive, EntityUid? exclude = null)
    {
        if ((_gameTicker.CurrentPreset ?? _gameTicker.Preset)?.ID != "Insurgency")
            return false;

        var limit = _config.GetCVar(CCVars.CMUInsurgencyXenoLimit);
        if (limit <= 0)
            return false;

        var count = 0;
        var members = EntityQueryEnumerator<XenoComponent, HiveMemberComponent>();
        while (members.MoveNext(out var uid, out var xeno, out var member))
        {
            if (member.Hive != hive || uid == exclude || xeno.Role == LesserDroneRole ||
                HasComp<XenoParasiteComponent>(uid) || _mobState.IsDead(uid) ||
                TerminatingOrDeleted(uid) || EntityManager.IsQueuedForDeletion(uid))
                continue;

            // An unclaimed embryo is still inside its host. A player already in one owns a slot.
            if (HasComp<BursterComponent>(uid) && !HasMind(uid))
                continue;

            if (++count >= limit)
                return true;
        }

        return false;
    }

    private bool HasMind(EntityUid uid) => TryComp(uid, out MindContainerComponent? mind) && mind.HasMind;

    private void OnCMUBurst(Entity<XenoComponent> larva, ref CMULarvaBurstEvent args)
    {
        if (larva.Comp.Role != LarvaRole || HasMind(larva) || _hive.GetHive(larva.Owner) is not { } hive ||
            !CMUAtLimit(hive, larva.Owner))
            return;

        args.Burrowed = true;
        QueueDel(larva);
        CancelPendingClaimForInvalidTarget(larva);
        _hive.CMUBankBurst(hive);
    }

    private void OnCMUXenoStateChanged(Entity<HiveMemberComponent> ent, ref MobStateChangedEvent args)
    {
        if (args.NewMobState == MobState.Dead && HasComp<XenoComponent>(ent) && _hive.GetHive(ent.Owner) is { } hive &&
            hive.Comp.BurrowedLarva > 0 && !hive.Comp.BurrowedLarvaEnabled)
            TryClaimForHive(hive);
    }
}
