using System.Linq;
using System.Numerics;
using Content.Server.Administration.Logs;
using Content.Server.Administration.Managers;
using Content.Server.CMU14.Expeditions;
using Content.Server.CMU14.Xenomorphs.Runner;
using Content.Server.EUI;
using Content.Server.NPC.Systems;
using Content.Server._RMC14.Xenonids.Hive;
using Content.Shared.Administration;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.Database;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Components;
using Content.Shared.Verbs;
using Content.Shared._RMC14.Xenonids.Hive;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Packs;

public sealed partial class CMUXenoPackSystem
{
    [Dependency] private IAdminManager _packAdmins = default!;
    [Dependency] private IAdminLogManager _packLog = default!;
    [Dependency] private EuiManager _packEui = default!;
    [Dependency] private XenoHiveSystem _packHives = default!;
    [Dependency] private NPCSteeringSystem _packSteering = default!;
    private int _nextPack;
    private EntityUid _eventHive;
    private TimeSpan _nextPackTick;
    private static readonly string[] PackCastes =
    [
        "Mixed", "Tier 1", "Builders", "Runner", "Drone", "Defender", "Sentinel", "Warrior",
        "Spitter", "Hivelord", "Ravager", "Praetorian", "Boiler", "Crusher", "Lurker",
    ];
    private static readonly string[] MixedPack =
        ["Warrior", "Ravager", "Spitter", "Drone", "Defender", "Boiler", "Runner", "Hivelord", "Praetorian", "Warrior"];
    private static readonly string[] YoungPack =
        ["Runner", "Defender", "Drone", "Runner", "Defender", "Drone", "Runner", "Defender", "Drone", "Runner"];
    private static readonly string[] BuilderPack = ["Drone", "Hivelord", "Drone"];

    private void InitializeXenoPanel()
    {
        SubscribeLocalEvent<CMUAdminXenoComponent, GetVerbsEvent<Verb>>(OnPackVerb);
        SubscribeLocalEvent<CMUAdminXenoComponent, PlayerAttachedEvent>(OnPackPossessed);
    }

    private void OnPackPossessed(Entity<CMUAdminXenoComponent> ent, ref PlayerAttachedEvent args)
    {
        RemCompDeferred<CMUXenoMarchComponent>(ent);
        RemCompDeferred<CMUAdminXenoComponent>(ent);
    }

    private void OnPackVerb(Entity<CMUAdminXenoComponent> ent, ref GetVerbsEvent<Verb> args)
    {
        if (!TryComp<ActorComponent>(args.User, out var actor) ||
            !_packAdmins.HasAdminFlag(actor.PlayerSession, AdminFlags.Admin)) return;
        var number = ent.Comp.Pack.Number;
        args.Verbs.Add(new Verb
        {
            Text = Loc.GetString("cmu-xeno-pick"),
            Act = () => _packEui.OpenEui(new CMUXenoPanelEui(number), actor.PlayerSession),
        });
    }

    private IEnumerable<IGrouping<AdminXenoPack, EntityUid>> ActivePacks()
    {
        var active = new List<(AdminXenoPack Pack, EntityUid Uid)>();
        var query = EntityQueryEnumerator<CMUAdminXenoComponent, MobStateComponent>();
        while (query.MoveNext(out var uid, out var member, out var life))
        {
            if (life.CurrentState == MobState.Dead || HasComp<ActorComponent>(uid) ||
                TerminatingOrDeleted(uid) || TerminatingOrDeleted(member.Pack.Grid)) continue;
            active.Add((member.Pack, uid));
        }
        return active.GroupBy(x => x.Pack, x => x.Uid).OrderBy(g => g.Key.Number);
    }

    public CMUXenoPanelState XenoPanelState(ref int selected, string status)
    {
        var state = new CMUXenoPanelState { Status = status, Castes = PackCastes.ToList() };
        state.Hive = HasComp<HiveComponent>(_distress.TheHive)
            ? Loc.GetString("cmu-xeno-hive", ("name", MetaData(_distress.TheHive).EntityName))
            : Loc.GetString("cmu-xeno-fallback");
        foreach (var members in ActivePacks())
        {
            var pack = members.Key;
            state.Packs.Add(new(pack.Number, $"#{pack.Number}  ·  {members.Count()} NPCs  ·  Map {Transform(pack.Grid).MapID}  ·  {pack.Order}"));
            if (selected == 0) selected = pack.Number;
            if (selected != pack.Number) continue;
            state.Selected = selected;
            var hive = Exists(pack.Hive) ? MetaData(pack.Hive).EntityName : "—";
            state.Summary = $"#{pack.Number}  ·  {hive}  ·  {pack.Order}";
            Vector2 At(Vector2i p) => _transform.ToMapCoordinates(Cell(pack.Grid, p)).Position;
            if (pack.Zone is {} zone)
            {
                var plan = zone.Construction;
                state.Zone = new CMUXenoZoneView((int) Transform(pack.Grid).MapID, At(zone.Center),
                    zone.Radius, zone.Layout, plan != null, zone.Patrol,
                    zone.Sources.Where(id => Exists(id)).Select(id => _transform.GetWorldPosition(id)).ToList(),
                    plan?.Planned.Where(p => !plan.Built.Contains(p)).Select(At).ToList() ?? [],
                    plan?.Planned.Where(plan.Built.Contains).Select(At).ToList() ?? []);
            }
            if (pack.Site is {} site)
                state.Summary += $"  ·  {site.Planned.Count(site.Built.Contains)} / {site.Planned.Count} resin tiles";
            foreach (var uid in members.OrderBy(u => u.Id))
            {
                var brain = Comp<CMURunnerCombatComponent>(uid);
                var ally = Comp<CMUCasteCoordinationComponent>(uid);
                var march = Comp<CMUXenoMarchComponent>(uid);
                var target = (ally.VehicleTarget ?? brain.Target) is {} enemy && Exists(enemy) && Transform(enemy).MapID == Transform(uid).MapID
                    ? _transform.GetWorldPosition(enemy) : (Vector2?) null;
                var alive = Comp<MobStateComponent>(uid).CurrentState == MobState.Alive;
                var name = $"#{uid.Id}  {march.Caste}  ·  {(alive ? brain.Decision.ToString() : "Critical")}";
                var action = ally.PanelPlan ?? brain.PlanReason;
                var summary = $"{name}\n{march.Job}  ·  {brain.Exchange}  ·  {action}";
                var detail = $"Claws landed  {brain.LandedSlashes}     Hits taken  {brain.DamageEvents}     Incoming DPS  {brain.IncomingDps:F1}\n" +
                    string.Join("    ", brain.AbilityUses.Take(6).Select(k => $"{k.Key} ×{k.Value}"));
                state.Members.Add(new CMUSquadMemberView(GetNetEntity(uid), name, (int) Transform(uid).MapID,
                    _transform.GetWorldPosition(uid), target, pack.Order == CMUXenoOrder.Release ? null : At(pack.Goal),
                    march.Panel is {} panel ? At(panel) : ally.ReturnRoute?.Shelter is {} refuge
                        ? _transform.ToMapCoordinates(refuge).Position : null,
                    ally.Withdrawing && ally.ReturnRoute is {} route
                        ? route.Steps.Skip(route.Next).Take(40).Select(p => _transform.ToMapCoordinates(p).Position).ToList()
                        : march.Route.Skip(march.Cursor).Take(40).Select(At).ToList(),
                    [], summary, detail, alive, ally.Withdrawing || !alive));
            }
        }
        selected = state.Selected;
        return state;
    }

    public string ControlPack(ICommonSession player, CMUXenoPanelMessage request, ref int selected)
    {
        var invalid = Loc.GetString("cmu-xeno-invalid");
        if (!_packAdmins.HasAdminFlag(player, AdminFlags.Admin) || !Enum.IsDefined(request.Order)) return invalid;
        if (request.Order == CMUXenoOrder.Refresh) return "";
        var group = ActivePacks().FirstOrDefault(g => g.Key.Number == request.Pack);
        if (request.Order == CMUXenoOrder.Select)
        {
            if (group == null) return invalid;
            selected = group.Key.Number;
            return "";
        }
        if (request.Order != CMUXenoOrder.Deploy && (selected != request.Pack || group == null)) return invalid;
        var grid = group?.Key.Grid ?? default;
        var tile = default(Vector2i);
        if (request.Order is CMUXenoOrder.ClearZone or CMUXenoOrder.FallBack)
        {
            if (group!.Key.Zone == null) return Loc.GetString("cmu-xeno-zone-missing");
            tile = group.Key.Zone.Center;
        }
        else if (request.Order is not (CMUXenoOrder.Release or CMUXenoOrder.Dismiss))
        {
            MapCoordinates point;
            if (request.Here && player.AttachedEntity is {} body && Exists(body))
                point = _transform.GetMapCoordinates(body);
            else if (!request.Here && float.IsFinite(request.X) && float.IsFinite(request.Y) &&
                     Math.Abs(request.X) <= 100000 && Math.Abs(request.Y) <= 100000 &&
                     _map.MapExists(new MapId(request.Map)))
                point = new MapCoordinates(new Vector2(request.X, request.Y), new MapId(request.Map));
            else return invalid;
            if (!_map.TryFindGridAt(point, out grid, out _) ||
                request.Order != CMUXenoOrder.Deploy && grid != group!.Key.Grid) return invalid;
            tile = _transform.ToCoordinates(grid, point).Position.Floored();
            if (!PackFloor(grid, Comp<MapGridComponent>(grid), tile)) return invalid;
        }

        if (request.Order is CMUXenoOrder.Deploy or CMUXenoOrder.Reinforce)
        {
            var existing = request.Order == CMUXenoOrder.Reinforce ? group : null;
            if (request.Count is < 1 or > 30 || !PackCastes.Contains(request.Caste) ||
                request.Count + (existing?.Count() ?? 0) > 30) return invalid;
            var pack = existing?.Key;
            var count = DeployPack(grid, tile, request.Caste, request.Count, ref pack, existing?.Count() ?? 0);
            if (count == 0 || pack == null) return Loc.GetString("cmu-xeno-no-room");
            selected = pack.Number;
            _packLog.Add(LogType.AdminCommands, LogImpact.Medium,
                $"{player.Name} deployed {count} {request.Caste} NPCs to xeno pack {selected} at {grid} {tile}");
            return Loc.GetString("cmu-xeno-spawned", ("count", count), ("requested", request.Count));
        }

        var members = group!.ToList();
        if (request.Order == CMUXenoOrder.Dismiss)
        {
            foreach (var uid in members) QueueDel(uid);
            selected = 0;
        }
        else
        {
            if (request.Order == CMUXenoOrder.Fortify &&
                !members.Any(u => Comp<CMUXenoMarchComponent>(u).Builder))
                return Loc.GetString("cmu-xeno-no-builders");
            if (!OrderPack(group!.Key, members, request.Order, tile, request.Layout, request.Radius, request.BuildZone, request.Patrol))
                return Loc.GetString("cmu-xeno-no-plan");
        }
        var details = request.Order == CMUXenoOrder.SetZone && group!.Key.Zone is {} zone
            ? $" radius={zone.Radius} build={zone.Construction != null} layout={zone.Layout} patrol={zone.Patrol}" : "";
        _packLog.Add(LogType.AdminCommands, LogImpact.Medium,
            $"{player.Name} issued {request.Order} to xeno pack {request.Pack} at {grid} {tile}{details}");
        return Loc.GetString("cmu-xeno-applied", ("count", members.Count));
    }
}
