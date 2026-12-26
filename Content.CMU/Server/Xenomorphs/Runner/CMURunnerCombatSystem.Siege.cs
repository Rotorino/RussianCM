using System.Numerics;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Bombard;
using Content.Shared._RMC14.Xenonids.Crest;
using Content.Shared._RMC14.Xenonids.Fortify;
using Content.Shared._RMC14.Smoke;
using Content.Shared.DoAfter;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared.Stunnable;
using Robust.Shared.Map;
using Robust.Shared.Maths;

namespace Content.Server.CMU14.Xenomorphs.Runner;

// Gas affects observation, never the collision mask used by a bullet.
public static class BoilerGas
{
    public static bool IsCloud(string? id) => id is "RMCSmokeAcid" or "RMCSmokeNeurotoxin"
        or "RMCSmokeAcidShroud" or "RMCSmokeNeurotoxinShroud" or "RMCSmokeAcidDeathcloud";

    // Walk all intersected grid cells, including both endpoints. At arm's
    // length the silhouettes are close enough to keep tracking.
    public static bool Obscures(HashSet<Vector2i> gas, Vector2 from, Vector2 to)
    {
        var delta = to - from;
        if (gas.Count == 0 || delta.LengthSquared() <= 1.5f * 1.5f) return false;
        var tile = from.Floored();
        var end = to.Floored();
        var dx = Math.Sign(delta.X);
        var dy = Math.Sign(delta.Y);
        var tx = dx == 0 ? float.PositiveInfinity : (tile.X + (dx > 0 ? 1 : 0) - from.X) / delta.X;
        var ty = dy == 0 ? float.PositiveInfinity : (tile.Y + (dy > 0 ? 1 : 0) - from.Y) / delta.Y;
        while (true)
        {
            if (gas.Contains(tile)) return true;
            if (tile == end) return false;
            var stepX = tile.X != end.X && (tile.Y == end.Y || tx <= ty);
            var stepY = tile.Y != end.Y && (tile.X == end.X || ty <= tx);
            if (stepX)
            {
                tile.X += dx;
                tx += MathF.Abs(1 / delta.X);
            }
            if (stepY)
            {
                tile.Y += dy;
                ty += MathF.Abs(1 / delta.Y);
            }
        }
    }
}

public sealed partial class CMUCasteCoordinationComponent
{
    public TimeSpan NextBombardCheck, AbortUntil, LastAbort, WaitingForMeleeUntil;
    public float WindupWounds;
    public bool BatteryDuty, BracedForBattery;
    public EntityUid? FrontGuard;
    public TimeSpan NextSortie, SortieUntil;
    public EntityCoordinates? Sortie;
    public (EntityCoordinates Report, float Reach)? SortieSightline;
    public bool Bombarding, ArtilleryStep;
    public CasteBombard? Salvo, Preparing;
    public bool StagingGas;
    public TimeSpan NextCloud;
}

public sealed class CasteBombard(EntityUid boiler, EntityCoordinates origin, EntityCoordinates aim,
    EntityCoordinates mark, TimeSpan started)
{
    public readonly EntityUid Boiler = boiler;
    public readonly EntityCoordinates Origin = origin, Aim = aim, Mark = mark;
    public readonly TimeSpan Started = started;
    public bool Committed, PlacedShield;
    public TimeSpan? FirstScreen;
    public EntityUid? Guard, Lead, Wing;

    public bool Assigned(EntityUid id) => id == Lead || id == Wing;

    public bool Screens(HashSet<Vector2i> gas, Vector2 from)
    {
        if (!BoilerGas.Obscures(gas, from, Mark.Position)) return false;
        foreach (var tile in gas)
            if (Vector2.DistanceSquared(tile + new Vector2(0.5f), Aim.Position) <= 9) return true;
        return false;
    }
}

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private SharedDoAfterSystem _batteryActions = default!;
    [Dependency] private XenoFortifySystem _fortify = default!;

    // Cancel only the native bombard action. Damage absorbed by a screen
    // is not damage to this gun, and a single round is not a burst.
    private bool AbortUnderFire(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent member, TimeSpan now)
    {
        if (!TryComp<DoAfterComponent>(uid, out var active) ||
            !_thresholds.TryGetIncapThreshold(uid, out var limit)) return false;
        foreach (var cast in active.DoAfters.Values)
        {
            if (cast.Args.Event is not XenoBombardDoAfterEvent || !_batteryActions.IsRunning(cast.Id)) continue;
            var remaining = (float)(cast.StartTime + cast.Args.Delay - now).TotalSeconds;
            if (remaining <= 0) return false;
            var hurt = WoundFraction(uid);
            var taken = hurt - member.WindupWounds;
            var rate = IncomingRate(brain.IncomingHits, now) / MathF.Max(1, limit.Value.Float());
            if (hurt < 0.52f && taken < 0.22f &&
                (taken < 0.085f || hurt + rate * (remaining + 0.8f) < 0.63f)) return false;
            _batteryActions.Cancel(cast.Id);
            member.Bombarding = member.ArtilleryStep = false;
            member.Salvo = member.Preparing = null;
            member.LastAbort = now;
            member.NextBombardCheck = member.AbortUntil = now + TimeSpan.FromSeconds(5);
            member.NextSupport = now;
            member.BreakApproach = !member.Withdrawing;
            member.ReadyAtNest = false;
            member.ReturnRoute = null;
            CountAbility(brain, "ActionXenoBombardCancelled");
            brain.Decision = RunnerDecision.ReturningToWeeds;
            brain.PlanReason = "Cancel bombardment under fire and clear the lane";
            return true;
        }
        return false;
    }

    private HashSet<Vector2i> NearbyGas(EntityCoordinates here)
    {
        var gas = new HashSet<Vector2i>();
        foreach (var cloud in _lookup.GetEntitiesInRange<EvenSmokeComponent>(_xform.ToMapCoordinates(here), 16))
        {
            var pos = _xform.GetMoverCoordinates(cloud.Owner);
            if (pos.EntityId == here.EntityId && BoilerGas.IsCloud(MetaData(cloud.Owner).EntityPrototype?.ID))
                gas.Add(pos.Position.Floored());
        }
        return gas;
    }

    // Budget for a stationary 4.5 s windup plus time to get behind cover.
    // Check every entry point, including ordinary solo casts on a descent floor.
    private bool CanHoldBombard(EntityUid uid, CMURunnerCombatComponent brain)
    {
        if (HasComp<ActiveDoAfterComponent>(uid)) return false;
        if (!TryComp<CMUCasteCoordinationComponent>(uid, out var battery)) return true;
        if (_time.CurTime < battery.AbortUntil) return false;
        var origin = _xform.GetMapCoordinates(uid);
        var rifles = 0;
        // A wounded gun needs room for a rifleman to step forward while
        // it is rooted. Do not rely on a builder absorbing the whole burst.
        var clearance = WoundFraction(uid) > 0.15f ? 11.5f : 10f;
        foreach (var marine in _lookup.GetEntitiesInRange<MarineComponent>(origin, clearance))
        {
            if (!_mob.IsAlive(marine.Owner) || !CanHunt(uid, marine.Owner) ||
                !_interaction.InRangeUnobstructed(uid, marine.Owner, clearance)) continue;
            if (origin.InRange(_xform.GetMapCoordinates(marine.Owner), 5) || ++rifles >= 2) return false;
        }
        if (!_thresholds.TryGetIncapThreshold(uid, out var limit)) return false;
        if (rifles > 0 && WoundFraction(uid) > 0.15f) return false;
        var incoming = Math.Max(rifles * 90, IncomingRate(brain.IncomingHits, _time.CurTime));
        return _damage.GetTotalDamage(uid).Float() + incoming * 5.25f < limit.Value.Float() * 0.8f;
    }

    // The native bombard component clamps the projectile at ten tiles even
    // though its cursor is valid out to fifteen. Leave the last half tile
    // for impact and allow the spreading edge to reach more distant rifles.
    private const float GlobReach = 10f;

    // Gas takes time to spread. Prefer the near side of a rifle line,
    // where the first two rings will cut several sightlines even if the
    // marines take a step towards the incoming glob.
    public static float ScreenValue(Vector2 impact, Vector2 rifle)
    {
        var range = rifle.Length();
        if (range < 1) return 0;
        var along = Vector2.Dot(impact, rifle / range);
        var margin = range - along;
        if (along <= 0 || margin < 0) return 0;
        var cross = Vector2.Distance(impact, rifle * (along / range));
        return Math.Max(0, 3 - cross * 1.7f) * Math.Clamp(margin / 1.5f, 0, 1);
    }

    // Match a healthy lead to a wing that can actually reach the same
    // crossing. The guard will be occupied protecting the stationary gun.
    private bool ReadyForSalvo(EntityUid id, CMUCasteCoordinationComponent mate, EntityUid? nest,
        TimeSpan now)
    {
        if (!AvailableFighter(id, mate, nest) || mate.Escort != null || mate.Finish != null ||
            mate.Opening != null || mate.BreakApproach || mate.PassContacts > 0 ||
            HasComp<XenoLeapingComponent>(id) || _flames.IsOnFire(id) ||
            !TryComp<CMURunnerCombatComponent>(id, out var other) || other.TookHit ||
            other.TackleTarget != null || other.Disengaging || other.EscapePoint != null) return false;
        var wounds = WoundFraction(id);
        if (wounds > 0.2f || mate.Withdrawing && (!_weeds.IsOnFriendlyWeeds(id) ||
            !CanRotate(id, mate, wounds, now))) return false;
        if (!IsFrontliner(id)) return true;
        var opener = Comp<CMUCasteCombatComponent>(id).Opener?.Id;
        foreach (var action in _actions.GetActions(id))
            if (MetaData(action.Owner).EntityPrototype?.ID == opener)
                return action.Comp.Enabled && (action.Comp.Cooldown is not {} cd ||
                    cd.End <= now + TimeSpan.FromSeconds(5.5));
        return false;
    }

    private bool PlanGasPush(EntityUid uid, CMUCasteCoordinationComponent gun, CasteBombard plan, TimeSpan now)
    {
        var post = plan.Origin;
        var mark = plan.Mark;
        var assigned = false;
        var best = float.MaxValue;
        var ready = new List<(EntityUid Id, Vector2 At, bool Melee)>();
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.ToMapCoordinates(post), 15))
        {
            var id = ally.Owner;
            var mate = ally.Comp;
            var melee = IsFrontliner(id);
            if (id == uid || !melee && (!IsBackliner(id) || IsArtillery(id)) ||
                !_coordinationHive.FromSameHive(uid, id) || !SharedRally(mate.Nest, gun.Nest)) continue;
            assigned |= melee;
            var at = _xform.GetMoverCoordinates(id);
            if (at.EntityId != post.EntityId || Vector2.DistanceSquared(at.Position, post.Position) > 49 ||
                Vector2.DistanceSquared(at.Position, mark.Position) > 225 ||
                !ReadyForSalvo(id, mate, gun.Nest, now) || VisibleRifle(id, 4, out _)) continue;
            if (mate.Strike is {} strike && (!HasBackup(id, strike) || strike.Screen != null ||
                Vector2.DistanceSquared(strike.Report.Position, mark.Position) > 36)) continue;
            if (FindGasStage(id, mate, plan, at, now) == null) continue;
            foreach (var wing in ready)
            {
                if (!melee && !wing.Melee || Vector2.DistanceSquared(at.Position, wing.At) > 36) continue;
                if (mate.Strike?.Partner(id) is {} partner && partner != wing.Id ||
                    Comp<CMUCasteCoordinationComponent>(wing.Id).Strike?.Partner(wing.Id) is {} otherPartner && otherPartner != id) continue;
                var score = (melee && wing.Melee ? 0 : 8) + Vector2.Distance(at.Position, wing.At) +
                            (WoundFraction(id) + WoundFraction(wing.Id)) * 5;
                if (score >= best) continue;
                best = score;
                var lead = melee && (!wing.Melee || Comp<CMUCasteCombatComponent>(id).Opener?.Id == "ActionXenoLunge");
                plan.Lead = lead ? id : wing.Id;
                plan.Wing = lead ? wing.Id : id;
            }
            ready.Add((id, at.Position, melee));
        }
        // Standalone artillery and construction-only teams can still fire.
        return !assigned || plan.Lead != null;
    }

    private bool BombardLane(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates here, TimeSpan now)
    {
        if (!TryComp<CMUCasteCombatComponent>(uid, out var kit) || kit.Opener?.Id != "ActionXenoBombard" ||
            HasComp<ActiveDoAfterComponent>(uid) || HasComp<StunnedComponent>(uid)) return false;
        if (now < a.NextBombardCheck) return a.ArtilleryStep;
        a.NextBombardCheck = now + TimeSpan.FromSeconds(0.45);
        a.ArtilleryStep = false;
        // ValidAction checks the enabled flag and cooldown without casting.
        // Do this before leaving rest, including for a wounded gun on weeds.
        if (ReadyAction(uid, "ActionXenoBombard") == null) return false;

        var origin = _xform.ToMapCoordinates(here);
        var guns = new Dictionary<EntityUid, MapCoordinates>();
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(origin, 13))
        {
            if (!SharedRally(ally.Comp.Nest, a.Nest) || !_mob.IsAlive(ally.Owner) ||
                !_coordinationHive.FromSameHive(uid, ally.Owner)) continue;
            // The scout must have its own current sightline. Do not
            // promote an old search target into live artillery tracking.
            if (ally.Owner != uid && TryComp<CMURunnerCombatComponent>(ally.Owner, out var scout) &&
                scout.Target is {} seenNow && !TerminatingOrDeleted(seenNow) && _mob.IsAlive(seenNow) &&
                CanHunt(uid, seenNow) && _interaction.InRangeUnobstructed(ally.Owner, seenNow, 10))
                guns[seenNow] = _xform.GetMapCoordinates(seenNow);
            foreach (var (shooter, at, seen) in ally.Comp.RecentRifles)
                if (now - seen < TimeSpan.FromSeconds(3) && origin.InRange(at, 15))
                    guns.TryAdd(shooter, at);
        }
        foreach (var rifle in _lookup.GetEntitiesInRange<MarineComponent>(origin, 12))
        {
            if (!CanHunt(uid, rifle.Owner) || !_mob.IsAlive(rifle.Owner) ||
                !_interaction.InRangeUnobstructed(uid, rifle.Owner, 12)) continue;
            var pos = _xform.GetMapCoordinates(rifle.Owner);
            if (origin.InRange(pos, 4)) return false;
            guns[rifle.Owner] = pos;
        }
        if (guns.Count == 0) return false;
        var gas = NearbyGas(here);
        var best = float.NegativeInfinity;
        var needsMargin = WoundFraction(uid) > 0.15f;
        var post = here;
        var aim = here;
        var mark = here;
        var (layer, mask) = _physics.GetHardCollision(uid);

        void Evaluate(EntityCoordinates at, float travel)
        {
            var source = _xform.ToMapCoordinates(at);
            var exposed = 0;
            foreach (var threat in guns.Values)
            {
                if (!source.InRange(threat, needsMargin ? 11.5f : 10f) || HasBallisticCover(source, threat)) continue;
                if (needsMargin || source.InRange(threat, 5) || ++exposed > 1) return;
            }
            foreach (var gun in guns.Values)
            {
                var range = Vector2.Distance(source.Position, gun.Position);
                if (range is < 6 or > 12.3f) continue;
                var ray = Bearing(gun.Position - source.Position);
                var landing = source.Offset(ray * Math.Min(GlobReach, range - 1.7f));
                var tile = _xform.ToCoordinates(here.EntityId, landing);
                if (gas.Contains(tile.Position.Floored()) || HasBallisticCover(source, landing)) continue;
                var score = -travel * 0.85f - exposed * 5 - Math.Abs(range - 10.25f);
                foreach (var other in guns.Values)
                {
                    var gap = Vector2.Distance(landing.Position, other.Position);
                    if (gap < 3) score += 4 - gap;
                    score += ScreenValue(landing.Position - source.Position, other.Position - source.Position);
                }
                if (score <= best) continue;
                // Avoid clipping a nearby resin jamb during launch.
                var side = new Vector2(-ray.Y, ray.X) * 0.2f;
                if (HasBallisticCover(source.Offset(side), landing.Offset(side)) ||
                    HasBallisticCover(source.Offset(-side), landing.Offset(-side))) continue;
                if (travel > 0 && !ClearReturnStep(uid, here, at, layer, mask)) continue;
                best = score;
                post = at;
                aim = tile;
                mark = _xform.ToCoordinates(here.EntityId, gun);
            }
        }
        Evaluate(here, 0);
        if (best < 3)
        {
            foreach (var (poly, cost) in ReachableFloor(here, layer, mask))
            {
                if (cost > 4.5f || Vector2.DistanceSquared(here.Position, poly.Coordinates.Position) < 0.36f) continue;
                Evaluate(poly.Coordinates, cost);
            }
        }
        if (!float.IsFinite(best)) return false;
        var order = new CasteBombard(uid, post, aim, mark, now);
        if (!PlanGasPush(uid, a, order, now))
        {
            a.WaitingForMeleeUntil = a.NextBombardCheck;
            a.Preparing = null;
            return false;
        }
        a.WaitingForMeleeUntil = default;
        if (HasComp<XenoRestingComponent>(uid))
        {
            LeaveRest(uid, brain);
            if (HasComp<XenoRestingComponent>(uid)) return false;
        }
        if (ReadyAction(uid, "ActionXenoBombard") == null) return false;
        if (post != here)
        {
            if (a.Withdrawing && WoundFraction(uid) > 0.15f &&
                !HasBallisticCover(_xform.ToMapCoordinates(mark), _xform.ToMapCoordinates(post)) &&
                Vector2.DistanceSquared(post.Position, mark.Position) <= 100) return false;
            Move(uid, post, 0.2f, immediate: true);
            brain.Decision = RunnerDecision.MovingBehindCover;
            brain.PlanReason = "Line up a long bombardment outside rifle range";
            a.ArtilleryStep = true;
            a.Preparing = order;
            AnnounceSalvo(a.Preparing, now);
            return true;
        }
        if (!TryCasteAction(uid, brain, uid, "ActionXenoBombard", aim)) return false;
        a.Preparing = null;
        a.Salvo = order;
        AnnounceSalvo(order, now);
        brain.Decision = RunnerDecision.UsingCasteAbility;
        brain.PlanReason = "Bombard the reported rifle lane to screen the crossing";
        return true;
    }
    private CasteBombard? LocalSalvo(EntityUid uid, CMUCasteCoordinationComponent member, TimeSpan now)
    {
        foreach (var other in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(uid), 13))
        {
            var current = other.Comp.ArtilleryStep ? other.Comp.Preparing : other.Comp.Salvo;
            if (current is not {} plan || now - plan.Started > TimeSpan.FromSeconds(11) ||
                !SharedRally(other.Comp.Nest, member.Nest) || !_coordinationHive.FromSameHive(uid, other.Owner)) continue;
            return plan;
        }
        return null;
    }

    private const float BatteryReserve = 0.32f;

    private bool IsArtillery(EntityUid id) =>
        TryComp<CMUCasteCombatComponent>(id, out var kit) && kit.Opener?.Id == "ActionXenoBombard";

    // The first puff at the aiming point may leave the other rifles in the
    // open. Wait behind cover while the cloud expands into the approach.
    private bool ScreenForming(EntityUid uid, CasteBombard plan, HashSet<Vector2i> smoke, EntityCoordinates here)
    {
        var step = here.Position + Bearing(plan.Mark.Position - here.Position) * 2;
        foreach (var enemy in _lookup.GetEntitiesInRange<MarineComponent>(_xform.ToMapCoordinates(here), 10))
        {
            if (!_mob.IsAlive(enemy.Owner) || !CanHunt(uid, enemy.Owner) ||
                !_interaction.InRangeUnobstructed(uid, enemy.Owner, 10)) continue;
            var at = _xform.GetMoverCoordinates(enemy.Owner);
            if (at.EntityId == here.EntityId && !BoilerGas.Obscures(smoke, step, at.Position)) return true;
        }
        return false;
    }

    // Budget the remaining crossing, not a fresh full approach each
    // time a blind round connects. Keep a reserve for the way home.
    public static bool ScreenReserve(float wounds, float rate, float gap, bool supported)
    {
        var exposure = Math.Clamp((gap - 3.5f) / 5, 0, 0.55f);
        return supported && wounds < 0.48f && wounds + rate * (0.35f + exposure) < 0.68f;
    }

    private bool CanPressScreen(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates here, TimeSpan now)
    {
        if (a.Strike is not { Screen: {} plan } strike || !IsFrontliner(uid) || a.PassContacts > 1 ||
            now - plan.Started > TimeSpan.FromSeconds(12) ||
            _flames.IsOnFire(uid) || !HasBackup(uid, strike) ||
            !_thresholds.TryGetIncapThreshold(uid, out var threshold)) return false;
        var mate = strike.Partner(uid);
        var supported = Vector2.DistanceSquared(here.Position, _xform.GetMoverCoordinates(mate).Position) <= 36 &&
                        !HasComp<StunnedComponent>(mate) && !_flames.IsOnFire(mate);
        var hp = MathF.Max(1, threshold.Value.Float());
        var gap = Vector2.Distance(here.Position, strike.Report.Position);
        var wounds = WoundFraction(uid);
        var rate = IncomingRate(brain.IncomingHits, now) / hp;
        if (!ScreenReserve(wounds, rate, gap, supported)) return false;
        var smoke = NearbyGas(here);
        if (a.PassContacts == 0) return plan.Screens(smoke, here.Position);

        // A cut into the cloud often puts the marine inside the distance
        // where concealment works. Require the route back to be screened
        // and a real ally still close enough for one follow-up.
        return now - a.LastContact <= TimeSpan.FromSeconds(1.15) &&
               wounds + rate * 0.65f < 0.34f && gap <= 3.5f &&
               Vector2.DistanceSquared(here.Position, _xform.GetMoverCoordinates(mate).Position) <= 20.25f &&
               plan.Screens(smoke, plan.Origin.Position) &&
               (smoke.Contains(here.Position.Floored()) || plan.Screens(smoke, here.Position));
    }

    private bool ProtectBattery(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent member,
        EntityCoordinates here, TimeSpan now)
    {
        var defender = HasComp<XenoCrestComponent>(uid);
        if (HasComp<ActiveDoAfterComponent>(uid) ||
            LocalSalvo(uid, member, now) is not {} plan || plan.Origin.EntityId != here.EntityId ||
            TerminatingOrDeleted(plan.Boiler) || !_mob.IsAlive(plan.Boiler) ||
            !TryComp<CMUCasteCoordinationComponent>(plan.Boiler, out var gun)) return false;
        var casting = gun.Bombarding && HasComp<ActiveDoAfterComponent>(plan.Boiler);
        // Hold the lane while the gun starts moving away from the muzzle.
        var exiting = defender && member.BatteryDuty && plan.Guard == uid && gun.Salvo == plan &&
                      now - plan.Started < TimeSpan.FromSeconds(6);
        if (!casting && !exiting && !(defender && gun.ArtilleryStep && gun.Preparing == plan)) return false;
        if (defender) member.FrontGuard = null;
        var start = exiting ? _xform.GetMoverCoordinates(plan.Boiler).Position : plan.Origin.Position;
        if (plan.Guard is {} guardId && guardId != uid && !TerminatingOrDeleted(guardId) &&
            _mob.IsAlive(guardId) && !HasComp<Robust.Shared.Player.ActorComponent>(guardId) &&
            (!defender || HasComp<XenoCrestComponent>(guardId)) &&
            WoundFraction(guardId) < BatteryReserve) return false;
        var threat = plan.Mark.Position;
        var latest = now - TimeSpan.FromSeconds(1);
        foreach (var (_, at, seen) in gun.RecentRifles)
        {
            if (seen <= latest || at.MapId != _xform.ToMapCoordinates(here).MapId) continue;
            latest = seen;
            threat = _xform.ToCoordinates(here.EntityId, at).Position;
        }
        var front = Bearing(threat - start);
        var guard = new EntityCoordinates(here.EntityId, start + front * 1.25f);
        if (Vector2.DistanceSquared(here.Position, guard.Position) > 49) return false;
        var (layer, mask) = _physics.GetHardCollision(uid);
        if (!OpenReturnFloor(_path.GetPoly(guard), here.EntityId, layer, mask)) return false;
        if (defender)
        {
            if (HasComp<XenoRestingComponent>(uid))
            {
                LeaveRest(uid, brain);
                if (HasComp<XenoRestingComponent>(uid)) return false;
            }
            if (!member.BatteryDuty)
            {
                CancelPincer(member);
                EndStrike(member);
                Stop(uid, brain);
                member.Withdrawing = member.ReadyAtNest = false;
                member.BatteryDuty = true;
            }
        }
        brain.TookHit = false;
        plan.Guard = uid;
        if (!defender && !plan.PlacedShield && now >= member.NextWall && TryBatteryPanel(uid, member, plan, threat, here, now))
        {
            plan.PlacedShield = true;
            brain.Decision = RunnerDecision.BuildingCover;
            brain.PlanReason = "Close a side lane without blocking the glob";
            return true;
        }
        var ready = InterceptsLane(threat, start, here.Position) &&
                    (!defender || Vector2.DistanceSquared(here.Position, start) >= 0.64f);
        member.NextSupport = now + TimeSpan.FromSeconds(0.12);
        brain.Decision = RunnerDecision.Screening;
        brain.PlanReason = ready ? "Shield the Boiler during bombardment" : "Get between the rifle and the Boiler";
        brain.Target = brain.SupportingMarine = null;
        if (ready)
        {
            _steering.Unregister(uid);
            if (defender && !_fortify.IsFortified(uid))
            {
                var facing = _xform.ToMapCoordinates(plan.Origin.Offset(front)).Position -
                             _xform.ToMapCoordinates(plan.Origin).Position;
                _xform.SetWorldRotation(uid, Angle.FromWorldVec(facing));
                // A lowered crest blocks Fortify. Keep it raised while
                // moving into a planned brace unless already taking fire.
                var crest = Comp<XenoCrestComponent>(uid);
                // Anchoring snaps to a tile. Only brace if the snapped body
                // is still in the lane, and never anchor on the gun itself.
                var center = here.Position.Floored() + new Vector2(0.5f);
                var canBrace = casting && now - plan.Started < TimeSpan.FromSeconds(2) &&
                               Vector2.DistanceSquared(center, start) > 0.6f &&
                               InterceptsLane(threat, start, center) && WoundFraction(uid) < 0.24f;
                if (canBrace && crest.Lowered)
                    TryCasteAction(uid, brain, uid, "ActionXenoToggleCrest");
                else if (canBrace && TryCasteAction(uid, brain, uid, "ActionXenoFortify"))
                    member.BracedForBattery = _fortify.IsFortified(uid);
                else if (!crest.Lowered && (casting || exiting || IncomingRate(brain.IncomingHits, now) > 0))
                    TryCasteAction(uid, brain, uid, "ActionXenoToggleCrest");
            }
        }
        else
            Move(uid, guard, 0.13f, immediate: true);
        return true;
    }

    // An unassigned Defender can escort a moving pair. Follow their
    // reported target, keeping a stride in front but never chasing alone.
    private bool JoinFront(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates here, TimeSpan now, float wounds, float rate)
    {
        var previous = a.FrontGuard;
        a.FrontGuard = null;
        if (a.Strike != null || a.Guarding != null || a.Escort != null || a.Finish != null ||
            a.Opening != null || a.PassContacts > 0 || a.BreakApproach || a.Pincer != null ||
            a.Withdrawing && (wounds > 0.18f || now - a.Departed < TimeSpan.FromSeconds(1.2)) ||
            wounds > (previous == null ? 0.27f : 0.43f) || wounds + rate * 0.55f > 0.62f ||
            !AvailableFighter(uid, a, a.Nest) || _flames.IsOnFire(uid) ||
            brain.Disengaging || brain.EscapePoint != null || brain.TackleTarget != null) return false;

        var best = float.PositiveInfinity;
        EntityUid? leader = null;
        EntityCoordinates destination = default;
        EntityUid? target = null;
        var staging = false;
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.ToMapCoordinates(here), 6))
        {
            var id = ally.Owner;
            var mate = ally.Comp;
            if (id == uid || !IsFrontliner(id) || mate.Withdrawing || mate.BreakApproach ||
                !AvailableFighter(id, mate, a.Nest) || !_coordinationHive.FromSameHive(uid, id)) continue;
            var at = _xform.GetMoverCoordinates(id);
            if (at.EntityId != here.EntityId) continue;
            var strike = mate.Strike;
            if (strike is not { Broken: false } || !HasBackup(id, strike))
            {
                if (!mate.StagingGas || best < 10) continue;
                staging = true;
                leader = id;
                destination = at;
                best = 10;
                continue;
            }
            if (strike.Report.EntityId != here.EntityId) continue;
            var forward = Bearing(strike.Report.Position - at.Position);
            var score = Vector2.Distance(at.Position, here.Position) - (id == previous ? 1 : 0) -
                        (strike.Screen != null ? 3 : 0);
            if (score >= best) continue;
            best = score;
            leader = id;
            staging = false;
            target = strike.Focus;
            var step = at.Offset(forward * 1.4f);
            destination = _steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(step)) ? step : at;
        }
        if (leader == null) return false;
        if (HasComp<XenoRestingComponent>(uid))
        {
            LeaveRest(uid, brain);
            if (HasComp<XenoRestingComponent>(uid)) return false;
        }
        if (a.Withdrawing)
        {
            Stop(uid, brain);
            a.Withdrawing = a.ReadyAtNest = false;
            a.ReturnRoute = null;
            a.LaunchWounds = wounds;
        }
        a.FrontGuard = leader;
        brain.TookHit = false;
        brain.Decision = staging ? RunnerDecision.WaitingForOpening : RunnerDecision.AdvancingTogether;
        brain.PlanReason = staging ? "Regroup with the attackers until the gas lands" : "Lead the push with the crest";
        if (target is {} enemy && !TerminatingOrDeleted(enemy) && _mob.IsAlive(enemy) && CanHunt(uid, enemy) &&
            _interaction.InRangeUnobstructed(uid, enemy, 3.5f))
        {
            brain.Target = enemy;
            if (TryCasteAction(uid, brain, enemy, "ActionXenoHeadbutt"))
            {
                brain.Decision = RunnerDecision.UsingCasteAbility;
                brain.PlanReason = "Headbutt the rifleman covering the push";
                return true;
            }
            // Hand control to the normal melee evaluator in contact.
            a.FrontGuard = null;
            brain.NextThink = now;
            return false;
        }
        if (!Comp<XenoCrestComponent>(uid).Lowered)
            TryCasteAction(uid, brain, uid, "ActionXenoToggleCrest");
        if (Vector2.DistanceSquared(here.Position, destination.Position) > 0.36f)
            Move(uid, destination, 0.35f, immediate: true);
        else
            _steering.Unregister(uid);
        return true;
    }

    // Only a real cloud along the reported crossing can release the pair.
    // A cancelled cast or a glob caught at the muzzle must not cause a rush.
    private void AnnounceSalvo(CasteBombard plan, TimeSpan now)
    {
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.ToMapCoordinates(plan.Origin), 7))
        {
            var id = ally.Owner;
            var member = ally.Comp;
            if (!plan.Assigned(id) || !TryComp<CMUCasteCoordinationComponent>(plan.Boiler, out var gun) ||
                !_coordinationHive.FromSameHive(id, plan.Boiler) || !ReadyForSalvo(id, member, gun.Nest, now) ||
                !TryComp<CMURunnerCombatComponent>(id, out var brain) ||
                brain.Target is {} enemy && CanPickOff(id, enemy, now)) continue;
            var here = _xform.GetMoverCoordinates(id);
            if (here.EntityId != plan.Origin.EntityId || !StageForGas(id, brain, member, plan, here, now)) continue;
            member.NextCloud = now + TimeSpan.FromSeconds(0.2);
            member.NextSupport = member.NextCloud;
        }
    }

    private bool StageForGas(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent member,
        CasteBombard plan, EntityCoordinates here, TimeSpan now)
    {
        if (member.Withdrawing && !ReadyForSalvo(uid, member, member.Nest, now) ||
            member.Strike is {} strike && (!plan.Assigned(uid) || !plan.Assigned(strike.Partner(uid)) ||
                strike.Screen != null || !HasBackup(uid, strike)) ||
            brain.TackleTarget != null || brain.Disengaging || brain.EscapePoint != null ||
            now - plan.Started > TimeSpan.FromSeconds(8.5) || !TryComp<CMUCasteCoordinationComponent>(plan.Boiler, out var gun) ||
            !_mob.IsAlive(plan.Boiler) || !gun.ArtilleryStep && !gun.Bombarding && now - plan.Started < TimeSpan.FromSeconds(4.5) ||
            VisibleRifle(uid, 4, out _) || Vector2.DistanceSquared(here.Position, plan.Origin.Position) > 49) return false;
        var stage = FindGasStage(uid, member, plan, here, now);
        if (stage is not {} at) return false;
        if (member.Withdrawing)
        {
            if (HasComp<XenoRestingComponent>(uid)) LeaveRest(uid, brain);
            if (HasComp<XenoRestingComponent>(uid)) return false;
            Stop(uid, brain);
            member.Withdrawing = member.ReadyAtNest = false;
            member.ReturnRoute = null;
            member.LaunchWounds = WoundFraction(uid);
        }
        // Updating the plan must release both halves of a preliminary
        // split, or the second fighter will still leap before impact.
        CancelPincer(member);
        if (Vector2.DistanceSquared(at.Position, here.Position) > 0.18f)
            Move(uid, at, 0.2f, immediate: true);
        else
            _steering.Unregister(uid);
        brain.Decision = RunnerDecision.WaitingForOpening;
        brain.PlanReason = "Stage on the protected side of the bombardment";
        member.StagingGas = true;
        brain.TookHit = false;
        return true;
    }

    // Check actual reachable staging space before spending the cooldown,
    // then resample it during the windup as resin or rifle lanes change.
    private EntityCoordinates? FindGasStage(EntityUid uid, CMUCasteCoordinationComponent member,
        CasteBombard plan, EntityCoordinates here, TimeSpan now)
    {
        var mark = _xform.ToMapCoordinates(plan.Mark);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var best = float.MaxValue;
        EntityCoordinates? stage = null;
        var forward = Bearing(plan.Mark.Position - plan.Origin.Position);
        var side = new Vector2(-forward.Y, forward.X);
        var posts = NearbyPosts(uid, here);
        var sign = Comp<CMUCasteCombatComponent>(uid).Opener?.Id == "ActionXenoLunge" ? 1 : -1;
        foreach (var (poly, travel) in ReachableFloor(here, layer, mask))
        {
            var pos = poly.Coordinates;
            var offset = pos.Position - plan.Origin.Position;
            if (travel > 6.5f || offset.LengthSquared() > 20 || Vector2.Dot(offset, forward) > 2) continue;
            var score = travel * 0.4f + Vector2.Distance(offset, side * sign * 1.5f) + Crowding(posts, pos.Position);
            if (score >= best || !HasBallisticCover(mark, _xform.ToMapCoordinates(pos)) &&
                Vector2.DistanceSquared(pos.Position, plan.Mark.Position) < 106 ||
                !ClearReturnStep(uid, here, pos, layer, mask)) continue;
            // The aimed rifle is not necessarily the one hitting us.
            foreach (var (_, rifle, seen) in member.RecentRifles)
            {
                if (now - seen < TimeSpan.FromSeconds(2) && rifle.InRange(_xform.ToMapCoordinates(pos), 10) &&
                    !HasBallisticCover(rifle, _xform.ToMapCoordinates(pos))) score += 5;
            }
            if (score >= best) continue;
            best = score;
            stage = pos;
        }
        // A sharp turn may hide every safe staging tile from the lead.
        // Back up along the clear launch lane first, then check the bend
        // again on the next decision. Don't stop in the exposed mouth.
        if (stage == null)
        {
            var distance = Vector2.Distance(here.Position, plan.Mark.Position);
            for (var back = 2.5f; back >= 0; back -= 0.5f)
            {
                var step = plan.Origin.Offset(-forward * back);
                if (Vector2.Distance(step.Position, plan.Mark.Position) < distance + 0.75f ||
                    !ClearReturnStep(uid, here, step, layer, mask)) continue;
                var score = Crowding(posts, step.Position) - back * .3f;
                if (score >= best) continue;
                best = score;
                stage = step;
            }
        }
        return stage;
    }

    private bool RespondToGas(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent member,
        EntityCoordinates here, TimeSpan now)
    {
        if (!IsFrontliner(uid) && !IsBackliner(uid) || IsArtillery(uid) ||
            member.Escort != null || member.BreakApproach ||
            brain.TookHit && !member.StagingGas && WoundFraction(uid) > 0.16f ||
            now < member.NextCloud || !AvailableFighter(uid, member, member.Nest)) return false;
        member.NextCloud = now + TimeSpan.FromSeconds(0.2);
        if (LocalSalvo(uid, member, now) is not {} plan || plan.Committed || plan.Origin.EntityId != here.EntityId ||
            plan.Lead != null && !plan.Assigned(uid) || plan.Lead == null && !IsFrontliner(uid))
            return false;
        var smoke = NearbyGas(here);
        if (now - plan.Started < TimeSpan.FromSeconds(4.5) || !plan.Screens(smoke, here.Position))
            return StageForGas(uid, brain, member, plan, here, now);
        // The order is shared. A spotter moving back from an escort must
        // not release both fighters on the very first puff while a second
        // rifle still has the crossing. Keep moving if already exposed.
        if (plan.Lead != null && plan.Lead != uid)
            return StageForGas(uid, brain, member, plan, here, now);
        plan.FirstScreen ??= now;
        if (now - plan.FirstScreen.Value < TimeSpan.FromSeconds(1.1) &&
            ScreenForming(uid, plan, smoke, here))
            return !member.Withdrawing && StageForGas(uid, brain, member, plan, here, now);
        if (member.Strike is {} current)
        {
            if (current.Partner(uid) == plan.Boiler || !HasBackup(uid, current) || current.Screen != null ||
                Vector2.DistanceSquared(here.Position, _xform.GetMoverCoordinates(current.Partner(uid)).Position) > 36 ||
                Vector2.DistanceSquared(current.Report.Position, plan.Mark.Position) > 36) return false;
            current.Screen = plan;
            current.Report = plan.Mark;
            member.StagingGas = false;
            plan.Committed = true;
            return false;
        }
        EntityUid? wing = null;
        var best = float.MaxValue;
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(uid), 7))
        {
            var id = ally.Owner;
            var mate = ally.Comp;
            if (id == uid || mate.Strike != null || mate.Finish != null || mate.Opening != null || mate.Escort != null ||
                Vector2.DistanceSquared(here.Position, _xform.GetMoverCoordinates(id).Position) > 36 ||
                mate.PassContacts > 0 || mate.BreakApproach || !AvailableFighter(id, mate, member.Nest) ||
                !_coordinationHive.FromSameHive(uid, id) || HasComp<XenoLeapingComponent>(id) ||
                !IsFrontliner(id) && !IsBackliner(id) && !HasComp<XenoCrestComponent>(id) ||
                id == plan.Boiler || WoundFraction(id) > 0.34f ||
                !TryComp<CMURunnerCombatComponent>(id, out var other) ||
                other.TookHit && WoundFraction(id) > 0.16f || _flames.IsOnFire(id)) continue;
            if (mate.Withdrawing && !ReadyForSalvo(id, mate, member.Nest, now)) continue;
            var score = Vector2.Distance(here.Position, _xform.GetMoverCoordinates(id).Position) +
                        WoundFraction(id) * 5 - (IsFrontliner(id) ? 4 : 0) - (id == plan.Wing ? 5 : 0);
            if (score >= best) continue;
            best = score;
            wing = id;
        }
        if (wing is not {} buddy) return false;
        foreach (var id in new[] { uid, buddy })
        {
            if (HasComp<XenoRestingComponent>(id)) LeaveRest(id, Comp<CMURunnerCombatComponent>(id));
            if (HasComp<XenoRestingComponent>(id)) return false;
        }
        StartStrike(uid, buddy, plan.Mark, now);
        member.Strike!.Screen = plan;
        plan.Committed = true;
        return AdvanceStrike(uid, brain, member, now);
    }

    private bool UseGasLane(EntityUid uid, CMURunnerCombatComponent brain, CasteStrike strike,
        EntityCoordinates here, EntityCoordinates ally, TimeSpan now)
    {
        if (!IsFrontliner(uid) || strike.Screen is not {} order || here.EntityId != order.Mark.EntityId ||
            now - order.Started > TimeSpan.FromSeconds(12) || brain.Disengaging ||
            Vector2.DistanceSquared(ally.Position, here.Position) > 36 || WoundFraction(uid) >= 0.48f ||
            HasComp<StunnedComponent>(uid) || HasComp<XenoRestingComponent>(uid)) return false;
        var offset = order.Mark.Position - here.Position;
        if (strike.Focus is {} contact && !TerminatingOrDeleted(contact) &&
            _interaction.InRangeUnobstructed(uid, contact, 10))
        {
            if (CanStrikeNow(uid, contact, now)) return false;
            offset = _xform.GetMoverCoordinates(contact).Position - here.Position;
        }
        if (offset.LengthSquared() <= 2.6f * 2.6f) return false;
        var smoke = NearbyGas(here);
        if (!order.Screens(smoke, here.Position)) return false;
        var forward = Bearing(offset);
        var side = new Vector2(-forward.Y, forward.X) * (strike.Lead == uid ? 1 : -1);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var distance = Math.Min(1.55f, offset.Length() - 2.25f);
        var spread = Math.Clamp(1.15f - Vector2.Dot(here.Position - ally.Position, side) * 0.5f, 0, 0.65f);
        // Short diagonal steps around a jamb still have to advance,
        // stay screened and keep the wing in supporting distance.
        foreach (var (advance, shift) in new[] { (distance, spread), (distance, 0f), (distance, -0.65f),
                     (0.45f, 1f), (0.45f, -1f) })
        {
            var step = here.Offset(forward * advance + side * shift);
            if (Vector2.DistanceSquared(step.Position, ally.Position) > 36) continue;
            if ((!order.Screens(smoke, step.Position) && advance > 0.65f) || !ClearReturnStep(uid, here, step, layer, mask)) continue;
            Move(uid, step, 0.12f, immediate: true);
            brain.Decision = RunnerDecision.AdvancingTogether;
            brain.TookHit = false;
            brain.PlanReason = "Close to ability range through Boiler gas";
            return true;
        }
        return false;
    }
}
