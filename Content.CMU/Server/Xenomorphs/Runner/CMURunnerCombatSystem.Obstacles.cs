using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.Shared._RMC14.Entrenching;
using Content.Shared._RMC14.Xenonids.Acid;
using Content.Shared.DoAfter;
using Content.Shared.Doors.Components;
using Content.Shared.Prying.Components;
using Content.Shared.Prying.Systems;
using Robust.Shared.Map.Components;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMUCasteCoordinationComponent
{
    public TimeSpan CheckPassage;
    public EntityUid? Clearing;
    public TimeSpan ClearingSince;
    public float ObstacleDamage;
}

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private PryingSystem _prying = default!;
    [Dependency] private SharedXenoAcidSystem _corrosion = default!;

    // Only clear the obstruction directly ahead. March orders, pursuit
    // and construction all use native interaction and weapon checks.
    private bool ClearPassage(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent a, TimeSpan now)
    {
        if (a.Clearing is {} cleared && TerminatingOrDeleted(cleared)) a.Clearing = null;
        if (a.Withdrawing || brain.EscapePoint != null || a.Bombarding || a.BatteryDuty ||
            a.Guarding != null || brain.Disengaging || WoundFraction(uid) > .55f) return false;
        if (HasComp<ActiveDoAfterComponent>(uid)) return a.Clearing != null;
        if (now < a.CheckPassage) return a.Clearing != null;
        a.CheckPassage = now + TimeSpan.FromSeconds(.2);
        var last = a.Clearing;
        a.Clearing = null;
        var here = _xform.GetMoverCoordinates(uid);
        var grid = here.EntityId;
        if (!TryComp<MapGridComponent>(grid, out var map)) return false;
        var tile = here.Position.Floored();
        TryComp<CMUXenoMarchComponent>(uid, out var march);
        TryComp<CMUPackTerrainComponent>(grid, out var terrain);
        if (TryComp<CMUAdminXenoComponent>(uid, out var admin))
            terrain = march?.Builder == true && admin.Pack.Construction != null
                ? admin.Pack.Construction : terrain ?? admin.Pack.AssaultTerrain ?? admin.Pack.Zone?.Survey;
        var fighting = brain.Target != null && brain.LastSeen is { } contact &&
                       contact.EntityId == grid && now - brain.SeenAt < TimeSpan.FromSeconds(4);
        var work = march?.Panel;
        if (fighting && brain.LastSeen is {} seen)
        {
            var offset = seen.Position - here.Position;
            if (offset.LengthSquared() < 1 || _steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(seen))) return false;
            for (var i = 1; i <= 4; i++)
                if (Check((here.Position + Bearing(offset) * (.45f*i)).Floored(), false)) return true;
        }
        else if (march != null)
        {
            if (work is {} panel && Check(panel, true)) return true;
            for (var i = march.Cursor; i < Math.Min(march.Cursor+5, march.Route.Count); i++)
            {
                var cell = march.Route[i];
                if (i < march.Route.Count - 1 && (march.Route[i+1]-tile).LengthSquared < (cell-tile).LengthSquared) continue;
                if (Check(cell, false)) return true;
            }
            if (march.Route.Count == 1 && (march.Route[0]-tile).LengthSquared > 4)
            {
                var dir = Bearing((Vector2)(march.Route[0]-tile));
                for (var i = 1; i <= 4; i++)
                    if (Check((here.Position + dir * (.45f*i)).Floored(), false)) return true;
            }
        }
        return false;

        bool Check(Vector2i cell, bool reclaim)
        {
            if ((cell-tile).LengthSquared > 4 || terrain?.DeniedUntil.GetValueOrDefault(cell) > now) return false;
            foreach (var obstacle in _exitMaps.GetAnchoredEntities(grid, map, cell))
            {
                var door = CompOrNull<DoorComponent>(obstacle);
                if (door == null && !HasComp<BarricadeComponent>(obstacle) ||
                    door != null && (reclaim || door.State is DoorState.Open or DoorState.Opening) ||
                    !_interaction.InRangeUnobstructed(uid, obstacle, 1.5f)) continue;
                if (last != obstacle)
                {
                    a.ClearingSince = now;
                    a.ObstacleDamage = 0;
                }
                if (door != null)
                {
                    if (door.State == DoorState.Closed && _resinDoors.TryOpen(obstacle, door, uid, quiet: true))
                        return Hold(obstacle, "Open the door on the route");
                    if (door.State == DoorState.Closed && door.CanPry && HasComp<PryingComponent>(uid) &&
                        _prying.TryPry(obstacle, uid, out var pry, uid) && pry != null)
                        return Hold(obstacle, "Pry the door on the route");
                    if (door.State is DoorState.Denying or DoorState.Closing) continue;
                    Reject(cell);
                    continue;
                }

                // Only send builders back to a breach in their own work
                // area. A barricade being cleared for a panel is already assigned.
                var works = admin?.Pack.Construction ?? terrain;
                if (!reclaim && works != null && works.Ground.Contains(cell) &&
                    !works.Planned.Contains(cell) && !works.Exclusion.Contains(cell))
                    works.Breakthroughs[cell] = (obstacle, now + TimeSpan.FromSeconds(5));
                var damage = _damage.GetTotalDamage(obstacle).Float();
                if (damage > a.ObstacleDamage)
                {
                    a.ObstacleDamage = damage;
                    a.ClearingSince = now;
                    if (reclaim && march != null) march.LastProgress = now;
                }
                if (now - a.ClearingSince > TimeSpan.FromSeconds(6))
                {
                    Reject(cell);
                    continue;
                }
                var canMelt = !_corrosion.IsMelted(obstacle) && (reclaim || !fighting) &&
                              HasComp<XenoAcidComponent>(uid);
                // Melee measures distance to the fixture. Acid's targeting
                // check uses the entity origin. Close the last half-step.
                var delta = _xform.GetMoverCoordinates(obstacle).Position - here.Position;
                if (canMelt && delta.LengthSquared() > 1.45f * 1.45f &&
                    now - a.ClearingSince < TimeSpan.FromSeconds(1.5))
                {
                    var near = here.Offset(delta - Bearing(delta) * 1.22f);
                    if (_steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(near)))
                    {
                        a.Clearing = obstacle;
                        Move(uid, near, .12f);
                        brain.PlanReason = "Step into corrosive acid range";
                        return true;
                    }
                }
                if (canMelt &&
                    (TryCasteAction(uid, brain, obstacle, "ActionXenoAcidStrong") ||
                     TryCasteAction(uid, brain, obstacle, "ActionXenoAcidNormal") ||
                     TryCasteAction(uid, brain, obstacle, "ActionXenoAcidWeak")))
                    return Hold(obstacle, reclaim ? "Melt the barricade to reclaim the resin site" : "Melt a passage through the barricade");

                if (!_melee.TryGetWeapon(uid, out var weaponId, out var weapon) ||
                    !_interaction.InRangeUnobstructed(uid, obstacle, _range.GetUserLightAttackRange(uid, obstacle, weapon))) continue;
                _combat.SetInCombatMode(uid, true);
                if (weapon.NextAttack <= now) _melee.AttemptLightAttack(uid, weaponId, weapon, obstacle);
                return Hold(obstacle, "Break through the barricade");
            }
            return false;
        }

        bool Hold(EntityUid obstacle, string reason)
        {
            a.Clearing = obstacle;
            _steering.Unregister(uid);
            brain.PlanReason = reason;
            brain.Decision = RunnerDecision.Pressing;
            return true;
        }

        void Reject(Vector2i cell)
        {
            if (terrain != null) terrain.DeniedUntil[cell] = now + TimeSpan.FromSeconds(15);
            if (march != null) march.NextRoute = default;
        }
    }
}
