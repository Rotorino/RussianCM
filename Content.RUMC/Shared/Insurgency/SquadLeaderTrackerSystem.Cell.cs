using Content.Shared._RMC14.Marines.Squads;
using Content.Shared.CMU14.Threats.Mobs.CLF;

namespace Content.Shared._RMC14.Tracker.SquadLeader;

public sealed partial class SquadLeaderTrackerSystem
{
    // A headset may already have selected a target outside the cell.
    public void RuMCInitCellTracker(EntityUid member)
    {
        var tracker = EnsureComp<SquadLeaderTrackerComponent>(member);
        tracker.TrackerModes = new(CMUSquadVisorModes);
        RuMCResetCellTarget((member, tracker));
    }

    private void RuMCResetCellTarget(Entity<SquadLeaderTrackerComponent> ent)
    {
        ent.Comp.ManualMode = false;
        ent.Comp.Target = null;
        SetMode(ent, SquadLeaderMode);
    }

    public void RuMCRemoveCellTracker(EntityUid member)
    {
        if (!_inventory.TryGetInventoryEntity<GrantSquadLeaderTrackerComponent>(member, out var gear))
        {
            RemCompDeferred<SquadLeaderTrackerComponent>(member);
            return;
        }

        if (TryComp(member, out SquadLeaderTrackerComponent? tracker))
            tracker.Target = null;
        ApplyGearTracker(member, gear.Comp!);
    }

    private bool RuMCCanViewTracker(Entity<SquadLeaderTrackerComponent> ent, EntityUid? viewer)
        => viewer == ent.Owner || !HasComp<CLFMemberComponent>(ent) ||
           viewer is { } actor && ent.Comp.TemporaryOverwatchEditors.Count > 0 &&
           ent.Comp.TemporaryOverwatchEditors.Contains(GetNetEntity(actor));

    [SubscribeLocalEvent]
    private void OnCellTrackerMessage(Entity<SquadLeaderTrackerComponent> ent, ref BoundUserInterfaceMessageAttempt args)
    {
        if (args.UiKey is SquadLeaderTrackerUI && !RuMCCanViewTracker(ent, args.Actor))
            args.Cancel();
    }

    // Succession changes the squad leader without removing and re-adding the squad's members.
    public void RuMCRefreshCell(Entity<SquadTeamComponent> squad)
    {
        SyncFireteams(squad.AsNullable());
        Dirty(squad);
    }
}
