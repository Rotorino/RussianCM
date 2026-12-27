using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.Shared._RMC14.Xenonids.Construction;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.DoAfter;
using Content.Shared.Doors.Components;
using Content.Shared.Doors.Systems;
using Content.Shared._RMC14.Xenonids.Weeds;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private SharedDoorSystem _resinDoors = default!;

    private bool MarchToSector(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        CMUXenoMarchComponent order, TimeSpan now)
    {
        if (order.District > 0 && order.Detour.Count > 0 && now < order.DetourUntil &&
            brain.EscapePoint == null && !HasComp<ActiveDoAfterComponent>(uid) &&
            now-a.LastRifleHit > TimeSpan.FromSeconds(2) && !VisibleRifle(uid,6,out _))
        {
            if (now < order.Check) return true;
            order.Check = now + TimeSpan.FromSeconds(.1);
            var start = _xform.GetMoverCoordinates(uid);
            while (order.Detour.Count > 0 && order.Detour[0] == start.Position.Floored())
                order.Detour.RemoveAt(0);
            if (order.Detour.Count > 0)
            {
                var step = order.Detour[0];
                brain.Decision = RunnerDecision.ReturningToCorner;
                Move(uid,new EntityCoordinates(start.EntityId,step.X+.5f,step.Y+.5f),.2f,true);
                return true;
            }
            order.NextRoute = default;
        }
        if (order.Route.Count == 0 || brain.EscapePoint != null ||
            a.Bombarding || a.BracedForBattery || a.Guarding != null || a.BatteryDuty || a.StagingGas) return false;
        TryComp<CMUAdminXenoComponent>(uid, out var admin);
        var recall = admin is { Arrived: false, Pack.Order: CMUXenoOrder.FallBack } &&
                     order.Work == null && !a.Withdrawing && !a.PressingContact &&
                     !HasComp<ActiveDoAfterComponent>(uid);
        if (!recall && now - a.LastRifleHit < TimeSpan.FromSeconds(2)) return false;
        if (now < order.Check) return true;
        if (!recall && brain.Target != null && now - brain.SeenAt < TimeSpan.FromSeconds(6)) return false;
        if (order.District > 0 && WoundFraction(uid) > .13f && _weeds.IsOnFriendlyWeeds(uid)) return false;
        if (a.Withdrawing && (!a.ReadyAtNest && WoundFraction(uid) > .05f ||
            now - a.LastRifleHit < TimeSpan.FromSeconds(6))) return false;
        if (!recall && (VisibleRifle(uid, order.Frontline ? 6 : 10, out _) || WoundFraction(uid) > .35f)) return false;
        if (recall)
        {
            EndStrike(a);
            FireWhileLeaving(uid, brain, a, now);
        }
        // A recovered pack must be able to leave a quiet nest even if the
        // nearby assault planner can no longer find a partner or a target.
        if (a.Withdrawing || brain.Target != null || brain.RestingInCover)
        {
            Stop(uid,brain);
            a.Withdrawing = a.ReadyAtNest = false;
            if (brain.RestingInCover) return true;
        }
        order.Check = now + TimeSpan.FromSeconds(.25);
        if (HasComp<ActiveDoAfterComponent>(uid)) return true;
        brain.Decision = order.Work == null ? RunnerDecision.AdvancingTogether : RunnerDecision.PushingWeeds;
        a.PanelPlan = null;
        brain.PlanReason = order.Work == null ? "Follow the pack route" :
            order.Job == "Seed" ? "Extend weeds into an uncovered patch" : "Move to the construction order";
        var here = _xform.GetMoverCoordinates(uid);
        var tile = here.Position.Floored();
        EntityCoordinates At(Vector2i p) => new(here.EntityId,p.X+.5f,p.Y+.5f);
        TryComp<CMUPackTerrainComponent>(here.EntityId,out var nav);
        if (admin != null)
        {
            if (here.EntityId != admin.Pack.Grid) return false;
            nav = admin.Pack.Construction ?? nav;
        }
        if (nav != null && nav.Gates.Count != 0)
        {
            for (var i=order.Cursor;i<Math.Min(order.Cursor+4,order.Route.Count);i++)
            {
                var gate = order.Route[i];
                if ((gate-tile).LengthSquared <= 2 && nav.Gates.TryGetValue(gate,out var door) &&
                    TryComp<DoorComponent>(door,out var comp) && comp.State == DoorState.Closed)
                {
                    _resinDoors.TryOpen(door,comp,uid);
                    break;
                }
            }
        }
        // Drop an obsolete rally when the march passes a fresh recovery site.
        if (a.Nest is {} old && (TerminatingOrDeleted(old) ||
            Vector2.DistanceSquared(_xform.GetMoverCoordinates(old).Position,here.Position)>81))
        {
            a.Nest = null;
            a.FindNestAt = default;
            a.Trail.Clear();
        }
        if (order.Work is {} work && TryComp<XenoConstructionComponent>(uid,out var builder))
        {
            var close = (work-tile).LengthSquared <= (order.District > 0 ? 4 : 9);
            if (now >= order.NextSeed && !_weeds.IsOnWeeds(uid) && (!order.Exact || tile != work) &&
                (nav == null || order.Panel == null && order.Job != "Seed" || !nav.Planned.Contains(tile)))
            {
                order.NextSeed = now + TimeSpan.FromSeconds(1);
                var growing = false;
                foreach (var nearby in _lookup.GetEntitiesInRange<XenoWeedsComponent>(_xform.GetMapCoordinates(uid),3.5f))
                    if (nearby.Comp.IsSource && _coordinationHive.FromSameHive(uid,nearby.Owner))
                    {
                        growing = true;
                        break;
                    }
                if (!growing && TryCasteAction(uid,brain,uid,"ActionXenoPlantWeeds"))
                {
                    brain.Decision = RunnerDecision.PlantingWeeds;
                    if (close) _steering.Unregister(uid);
                    return true;
                }
            }
            if (order.Panel is {} panel && order.Module is {} section && nav != null)
            {
                if (nav.Built.Contains(panel)) return true;
                if ((panel-tile).LengthSquared <= 2 && tile != panel)
                {
                    _steering.Unregister(uid);
                    var door = section.IsDoor;
                    if (now < a.NextWall || _weeds.GetWeedsOnFloor(At(panel)) == null)
                    {
                        if (tile != work && _weeds.GetWeedsOnFloor(At(panel)) == null)
                            Move(uid,At(work),.25f);
                        return true;
                    }
                    a.NextWall = now + TimeSpan.FromSeconds(.55);
                    if (_resin.GetBuildableVariant((uid,builder),door ? "DoorXenoResin" : "WallXenoResin") is not {} id ||
                        !CMUXenoPackSystem.FitsPanel(nav,panel,door) ||
                        _resin.CheckSecreteOnTile((uid,builder),id,At(panel),true,true,false,true) != XenoSecreteTileResult.Allowed ||
                        !_resin.TryStartSecrete((uid,builder),id,At(panel))) return true;
                    a.WallSite = At(panel);
                    a.PanelPlan = section.Design+" "+section.Piece;
                    brain.PlanReason = "Grow "+a.PanelPlan;
                    brain.Decision = RunnerDecision.BuildingCover;
                    return true;
                }
                if ((tile-work).LengthSquared <= 2)
                {
                    Move(uid,At(work),.25f);
                    return true;
                }
            }
            else if (close)
            {
                if (order.Job is "Spread" or "Seed")
                {
                    if (tile != work && _weeds.GetWeedsOnFloor(At(work)) == null)
                        Move(uid,At(work),.25f);
                    else
                        _steering.Unregister(uid);
                    return true;
                }
                var delta = At(order.Facing).Position-At(work).Position;
                var axis = delta.LengthSquared() > 0 ? Vector2.Normalize(delta) : Vector2.UnitX;
                if (now >= a.NextWall && BuildScreen(uid,brain,builder,a,here,At(work),axis,0,now,order.Exact ? work : null))
                    return true;
                if (a.ReserveUntil <= now)
                {
                    brain.Decision = RunnerDecision.DefendingWeeds;
                    _steering.Unregister(uid);
                }
                return true;
            }
        }
        var path = order.Route;
        var nearest = order.Cursor;
        for (var i=order.Cursor+1; i<Math.Min(order.Cursor+10,path.Count);i++)
            if ((path[i]-tile).LengthSquared <= (path[nearest]-tile).LengthSquared) nearest=i;
        order.Cursor=nearest;
        var goal = path[Math.Min(order.Cursor+3,path.Count-1)];
        if (order.Work == null && StageAtRally(uid, brain, order, here, path[^1]))
            return true;
        if ((path[^1]-tile).LengthSquared <= 2)
        {
            if (admin != null) admin.Arrived = true;
            brain.Decision = RunnerDecision.WaitingForBackup;
            _steering.Unregister(uid);
            return true;
        }
        var stepGoal = At(goal);
        if (!_steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(stepGoal)))
            stepGoal = At(path[Math.Min(order.Cursor + 1, path.Count - 1)]);
        else if (order.Work == null)
            stepGoal = MarchLane(uid, here, stepGoal);
        Move(uid, stepGoal, .45f);
        return true;
    }
}
