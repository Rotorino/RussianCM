using System.Linq;
using System.Numerics;
using Content.Server._RMC14.TacticalMap;
using Content.Server.CMU14.Cmtv;
using Content.Server.Administration.Managers;
using Content.Server.GameTicking;
using Content.Server.GameTicking.Rules;
using Content.Server.Ghost;
using Content.Server.Ghost.Roles.Components;
using Content.Server.Mind;
using Content.Server.NPC.HTN;
using Content.Shared._RMC14.Admin.AdminGhost;
using Content.Shared._RMC14.Xenonids;
using Content.Shared._RMC14.TacticalMap;
using Content.Shared._RMC14.Xenonids.CriticalGrace;
using Content.Shared._RMC14.Xenonids.Evolution;
using Content.Shared._RMC14.Xenonids.Hive;
using Content.Shared.Actions;
using Content.Shared.CCVar;
using Content.Shared.CMU14.Round.GunGame;
using Content.Shared.CMU14.Threats.Mobs.Biomorph;
using Content.Shared.CMU14.Threats.Mobs.Wendigo;
using Content.Shared.CMU14.Threats.Mobs.Wendigo.Pack;
using Content.Shared.GameTicking;
using Content.Shared.GameTicking.Components;
using Content.Shared.Ghost.Components;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Inventory;
using Content.Shared.Item;
using Content.Shared.Mind;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Systems;
using Content.Shared.Projectiles;
using Content.Shared.Roles;
using Content.Shared.Roles.Components;
using Content.Shared.Storage.EntitySystems;
using Content.Shared.Throwing;
using Content.Shared.Weapons.Ranged.Components;
using Robust.Shared.Containers;
using Robust.Shared.Configuration;
using Robust.Shared.Map;
using Robust.Shared.Network;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;
using Robust.Shared.Random;

namespace Content.Server.CMU14.Round.GunGame;

public sealed partial class CMUGunGameRuleSystem : GameRuleSystem<CMUGunGameRuleComponent>
{
    [Dependency] private AuRoundSystem _round = default!;
    [Dependency] private IAdminManager _admins = default!;
    [Dependency] private IConfigurationManager _config = default!;
    [Dependency] private CmtvSystem _broadcast = default!;
    [Dependency] private GhostSystem _ghost = default!;
    [Dependency] private ISharedPlayerManager _players = default!;
    [Dependency] private MindSystem _mind = default!;
    [Dependency] private SharedRoleSystem _roles = default!;
    [Dependency] private SharedXenoHiveSystem _hive = default!;
    [Dependency] private SharedActionsSystem _actions = default!;
    [Dependency] private MetaDataSystem _meta = default!;
    [Dependency] private SharedHandsSystem _hands = default!;
    [Dependency] private InventorySystem _inventory = default!;
    [Dependency] private SharedStorageSystem _storage = default!;
    [Dependency] private SharedContainerSystem _containers = default!;
    [Dependency] private SharedTransformSystem _transform = default!;
    [Dependency] private IPrototypeManager _prototypes = default!;
    [Dependency] private SharedAppearanceSystem _appearance = default!;
    [Dependency] private TacticalMapSystem _tacticalMap = default!;

    private readonly Dictionary<NetUserId, CMUGunGameLook> _looks = new();
    private static readonly TimeSpan RadarGrace = TimeSpan.FromSeconds(4);

    public override void Initialize()
    {
        base.Initialize();
        SubscribeNetworkEvent<CMUGunGameLookRequest>(OnLook);
        SubscribeNetworkEvent<CMUGunGameJoinRequest>(OnJoinRequest);
        SubscribeLocalEvent<RoundRestartCleanupEvent>(_ => _looks.Clear());
        SubscribeLocalEvent<RulePlayerSpawningEvent>(OnRoundStart);
        SubscribeLocalEvent<PlayerBeforeSpawnEvent>(OnLateJoin);
        SubscribeLocalEvent<CMUGunGameFighterComponent, UpdateMobStateEvent>(OnGrace, after: [typeof(CriticalGraceSystem)]);
        SubscribeLocalEvent<CMUGunGameFighterComponent, MobStateChangedEvent>(OnStateChanged);
        SubscribeLocalEvent<CMUGunGameFighterComponent, PickupAttemptEvent>(OnPickup);
    }

    private void OnLook(CMUGunGameLookRequest ev, EntitySessionEventArgs args)
    {
        if ((GameTicker.CurrentPreset ?? GameTicker.Preset)?.ID != "CMUGunGame" || !ev.Look.IsValid ||
            GameTicker.RunLevel == GameRunLevel.PostRound ||
            !GameTicker.PlayerGameStatuses.TryGetValue(args.SenderSession.UserId, out var status) ||
            status == PlayerGameStatus.JoinedGame)
            return;

        _looks[args.SenderSession.UserId] = ev.Look;
    }

    protected override void Added(EntityUid uid, CMUGunGameRuleComponent component, GameRuleComponent gameRule,
        GameRuleAddedEvent args)
    {
        if (GameTicker.CurrentPreset is { ID: "CMUGunGame" } preset)
            _round.SelectGunGamePlanet(preset);
    }

    protected override void Started(EntityUid uid, CMUGunGameRuleComponent component, GameRuleComponent gameRule,
        GameRuleStartedEvent args)
    {
        component.Stages = RollLadder(component);
    }

    internal List<CMUGunGameStage> RollLadder(CMUGunGameRuleComponent rule)
    {
        // Draw once for the whole round. Unused starting pistols can still turn up later.
        var opener = RobustRandom.Pick(rule.Pistols);
        var weapons = rule.Weapons.Concat(rule.Pistols).Where(s => s != opener).ToList();
        var threats = rule.Threats.ToList();
        var xenos = rule.Xenos.ToList();
        RobustRandom.Shuffle(weapons);
        RobustRandom.Shuffle(threats);
        RobustRandom.Shuffle(xenos);

        // Reserve the first shuffled xeno for the finale. Place the rest between guns.
        var ladder = new List<CMUGunGameStage>(32) { opener };
        ladder.AddRange(weapons.Take(23));
        var gaps = Enumerable.Range(1, ladder.Count - 1).ToList();
        RobustRandom.Shuffle(gaps);
        var creatures = threats.Take(4).Concat(xenos.Skip(1).Take(3)).ToList();
        RobustRandom.Shuffle(creatures);
        var index = 0;
        foreach (var gap in gaps.Take(creatures.Count).OrderDescending())
            ladder.Insert(gap, creatures[index++]);
        ladder.Add(xenos[0]);
        return ladder;
    }

    private void OnRoundStart(RulePlayerSpawningEvent ev)
    {
        var rules = QueryActiveRules();
        if (!rules.MoveNext(out var uid, out _, out var rule, out _))
            return;

        PrepareArena(rule, GameTicker.DefaultMap, ev.PlayerPool.Count);
        foreach (var session in ev.PlayerPool)
        {
            if (_broadcast.IsCameraAccount(session.UserId))
            {
                GameTicker.JoinAsObserver(session);
                continue;
            }

            Join((uid, rule), session, ev.Profiles[session.UserId].Name);
            GameTicker.PlayerJoinGame(session);
        }
        ev.PlayerPool.Clear();
        ChatManager.DispatchServerAnnouncement(Loc.GetString("cmu-gun-game-start"));
    }

    private void OnJoinRequest(CMUGunGameJoinRequest ev, EntitySessionEventArgs args)
    {
        var session = args.SenderSession;
        if (GameTicker.RunLevel != GameRunLevel.InRound || GameTicker.DisallowLateJoin ||
            (GameTicker.CurrentPreset ?? GameTicker.Preset)?.ID != "CMUGunGame" ||
            !GameTicker.PlayerGameStatuses.TryGetValue(session.UserId, out var status) ||
            status == PlayerGameStatus.JoinedGame || !ev.Look.IsValid || !TryGetArena(out _))
            return;

        _looks[session.UserId] = ev.Look;
        LateJoin(session);
    }

    internal void JoinFromGhost(ICommonSession session)
    {
        if (GameTicker.RunLevel != GameRunLevel.InRound || !TryGetArena(out var arena) ||
            !GameTicker.PlayerGameStatuses.TryGetValue(session.UserId, out var status) ||
            status != PlayerGameStatus.JoinedGame || _broadcast.IsCameraAccount(session.UserId) ||
            session.AttachedEntity is not { } ghost || !HasComp<GhostComponent>(ghost) ||
            HasComp<RMCAdminGhostComponent>(ghost) ||
            !_mind.TryGetMind(session.UserId, out var mindId, out var mind) || mind.CurrentEntity != ghost)
            return;

        if (!arena.Comp.Players.TryGetValue(mindId.Value, out var player))
        {
            if (!GameTicker.DisallowLateJoin && mind.OwnedEntity == ghost && _roles.MindHasRole<ObserverRoleComponent>(mindId.Value))
                LateJoin(session);
            return;
        }

        // Pending replacements (including missing bodies) are already handled by ActiveTick.
        // Reclaiming a fighter must never refill their health or equipment.
        if (player.Respawning || player.Advancing || TerminatingOrDeleted(player.Body))
            return;

        if (mind.OwnedEntity == player.Body)
            _mind.UnVisit(session);
        else if (mind.OwnedEntity == ghost && !_mind.TryGetMind(player.Body, out _, out _))
            _mind.TransferTo(mindId.Value, player.Body, ghostCheckOverride: true);
    }

    private void LateJoin(ICommonSession session)
    {
        // Use the normal late-join checks, but Gun Game has no station job to select.
        if (_admins.IsAdmin(session) && _config.GetCVar(CCVars.AdminDeadminOnJoin))
            _admins.DeAdmin(session);
        GameTicker.MakeJoinGame(session, EntityUid.Invalid);
    }

    private bool TryGetArena(out Entity<CMUGunGameRuleComponent> arena)
    {
        arena = default;
        var rules = QueryActiveRules();
        if (!rules.MoveNext(out var uid, out _, out var rule, out _) || rule.Spawns.Length == 0 ||
            rule.Winner != null || !rule.Center.IsValid(EntityManager))
            return false;

        arena = (uid, rule);
        return true;
    }

    private void OnLateJoin(PlayerBeforeSpawnEvent ev)
    {
        if (!ev.LateJoin || ev.Handled || GameTicker.RunLevel == GameRunLevel.PostRound || !TryGetArena(out var arena))
            return;

        Join(arena, ev.Player, ev.Profile.Name);
        ev.Handled = true;
    }

    private void Join(Entity<CMUGunGameRuleComponent> rule, ICommonSession session, string name)
    {
        var mind = _mind.GetMind(session.UserId) ?? _mind.CreateMind(session.UserId, name).Owner;
        if (_roles.MindHasRole<ObserverRoleComponent>(mind))
            _roles.MindRemoveRole<ObserverRoleComponent>(mind);
        JoinMind(rule, mind, name, _looks.GetValueOrDefault(session.UserId));
    }

    internal void JoinMind(Entity<CMUGunGameRuleComponent> rule, EntityUid mind, string name, CMUGunGameLook look = default)
    {
        if (rule.Comp.Players.ContainsKey(mind))
            return;

        var player = new CMUGunGamePlayer(mind, name, look);
        rule.Comp.Players.Add(mind, player);
        if (PickSpawn(rule.Comp, player) is { } at)
            SpawnStage(rule, player, at);
        else
            WaitForSpawn(rule.Comp, player, joining: true);
    }

    private void WaitForSpawn(CMUGunGameRuleComponent rule, CMUGunGamePlayer player, bool joining = false)
    {
        player.Respawning = true;
        var mind = Comp<MindComponent>(player.Mind);
        var observing = HasComp<GhostComponent>(mind.CurrentEntity);
        if ((!joining && observing) || !_players.TryGetSessionById(mind.UserId, out var session))
            return;

        // Joined players need an eye until ActiveTick can transfer them to a fighter.
        if (!observing)
            _ghost.SpawnGhost((player.Mind, mind), rule.Center);
        ChatManager.DispatchServerMessage(session, Loc.GetString("cmu-gun-game-waiting"));
    }

    private void SpawnStage(Entity<CMUGunGameRuleComponent> rule, CMUGunGamePlayer player, EntityCoordinates at)
    {
        var stage = rule.Comp.Stages[player.Stage];
        var old = player.Body;
        // Remove these before MapInit can advertise a ghost role.
        var body = EntityManager.CreateEntityUninitialized(stage.Body, at);
        RemComp<GhostTakeoverAvailableComponent>(body);
        RemComp<GhostRoleComponent>(body);
        // Arena creatures have no NPC controller, pack allies, or infection team.
        RemComp<HTNComponent>(body);
        RemComp<CMUWendigoJobComponent>(body);
        RemComp<CMUWendigoPackComponent>(body);
        RemComp<BiomorphComponent>(body);
        EntityManager.InitializeAndStartEntity(body, true);
        if (HasComp<XenoComponent>(body))
        {
            // Initialization assigns the round hive and can add evolution back for strains.
            _hive.SetHive(body, null);
            _appearance.SetData(body, XenoHiveVisuals.Color, player.Look.XenoColor);
            RemComp<XenoEvolutionComponent>(body);
            RemComp<XenoDevolveComponent>(body);
        }

        if (stage.Weapon == null)
        {
            foreach (var action in _actions.GetActions(body).ToArray())
            {
                if (MetaData(action.Owner).EntityPrototype?.ID is "ActionXenoEvolve" or "ActionXenoDevolve" or "ActionXenoWatch")
                    _actions.RemoveAction(body, action.Owner);
            }
        }

        if (stage.Body.Id == "CMUGunGameMarine")
        {
            var outfit = AddComp<CMUGunGameOutfitComponent>(body);
            outfit.Look = player.Look;
            Dirty(body, outfit);
        }

        _meta.SetEntityName(body, player.Name);
        var fighter = AddComp<CMUGunGameFighterComponent>(body);
        fighter.Rule = rule.Owner;
        fighter.Mind = player.Mind;

        if (player.Weapon is { } previous)
            QueueDel(previous);
        player.Body = body;
        player.Weapon = null;
        if (player.Respawning || TerminatingOrDeleted(old))
        {
            player.Relocating = false;
            player.RadarVisibleAt = Timing.CurTime + RadarGrace;
        }
        player.Respawning = false;
        var advanced = player.Advancing;
        player.Advancing = false;
        if (stage.Weapon is { } weapon)
        {
            var gun = SpawnAtPosition(weapon, at);
            player.Weapon = gun;
            _hands.TryPickupAnyHand(body, gun);
        }
        if (stage.Magazine is { } magazine && _inventory.TryGetSlotEntity(body, "pocket1", out var pouch))
        {
            for (var i = 0; i < 2; i++)
                _storage.Insert(pouch.Value, SpawnAtPosition(magazine, at), out _, playSound: false);
        }

        if (!HasComp<TacticalMapUserComponent>(body))
            _tacticalMap.GrantColonyMap(body);

        AddComp<CMUGunGameRadarComponent>(body);
        var hud = AddComp<CMUGunGameComponent>(body);
        hud.Level = player.Stage + 1;
        hud.Total = rule.Comp.Stages.Count;
        hud.Stage = stage.Label is { } label ? Loc.GetString(label) : _prototypes.Index(stage.Weapon ?? stage.Body).Name;
        SetDestination(rule.Comp, (body, hud));
        _mind.TransferTo(player.Mind, body, ghostCheckOverride: true);
        if (advanced)
            AnnounceAdvance(rule.Comp, player, hud);
        if (old.IsValid() && !TerminatingOrDeleted(old))
            QueueDel(old);
    }

    private void AnnounceAdvance(CMUGunGameRuleComponent rule, CMUGunGamePlayer player, CMUGunGameComponent hud)
    {
        // A tie keeps the first player to reach that stage at the top.
        if (hud.Level > rule.LeaderLevel)
        {
            rule.LeaderLevel = hud.Level;
            rule.Leader = player.Name;
            foreach (var fighter in rule.Players.Values)
            {
                if (!TryComp(fighter.Body, out CMUGunGameComponent? other))
                    continue;
                other.Leader = rule.Leader;
                other.LeaderLevel = rule.LeaderLevel;
                Dirty(fighter.Body, other);
            }
        }

        RaiseNetworkEvent(new CMUGunGameAdvanceEvent(player.Name, hud.Level, hud.Stage));
    }

    private void OnPickup(Entity<CMUGunGameFighterComponent> ent, ref PickupAttemptEvent ev)
    {
        if (HasComp<GunComponent>(ev.Item) && TryComp(ent.Comp.Rule, out CMUGunGameRuleComponent? rule) &&
            rule.Players.TryGetValue(ent.Comp.Mind, out var player) && player.Weapon != ev.Item)
            ev.Cancel();
    }

    // CriticalGraceSystem rechecks thresholds without an origin when grace expires.
    // Remember the hit that crossed the threshold, but award nothing until the actual transition.
    private void OnGrace(Entity<CMUGunGameFighterComponent> ent, ref UpdateMobStateEvent ev)
    {
        if (ev.Origin == null || !TryComp(ent, out InCriticalGraceComponent? grace) || grace.Over ||
            ent.Comp.GraceEndsAt == grace.GraceEndsAt || !TryComp(ent.Comp.Rule, out CMUGunGameRuleComponent? rule))
            return;

        ent.Comp.GraceEndsAt = grace.GraceEndsAt;
        ent.Comp.GraceAttacker = ResolveAttacker(rule, ev.Origin)?.Body;
    }

    private void OnStateChanged(Entity<CMUGunGameFighterComponent> ent, ref MobStateChangedEvent ev)
    {
        if (ev.OldMobState != MobState.Alive || ev.NewMobState is not (MobState.Critical or MobState.Dead) ||
            !TryComp(ent.Comp.Rule, out CMUGunGameRuleComponent? rule) || !GameTicker.IsGameRuleActive(ent.Comp.Rule) ||
            rule.Winner != null || !rule.Players.TryGetValue(ent.Comp.Mind, out var victim) ||
            victim.Body != ent.Owner || victim.Respawning)
            return;

        // Never replace bodies from inside a damage event. A crit followed by death counts only once.
        victim.Respawning = true;
        var origin = ev.Origin;
        if (origin == null && TryComp(ent, out InCriticalGraceComponent? grace) &&
            grace.GraceEndsAt == ent.Comp.GraceEndsAt)
            origin = ent.Comp.GraceAttacker;
        if (ResolveAttacker(rule, origin) is not { } attacker || attacker == victim ||
            attacker.Advancing || attacker.Respawning)
            return;

        if (attacker.Stage + 1 == rule.Stages.Count)
        {
            rule.Winner = attacker.Name;
            return;
        }

        attacker.Stage++;
        attacker.Advancing = true;
    }

    private CMUGunGamePlayer? ResolveAttacker(CMUGunGameRuleComponent rule, EntityUid? origin)
    {
        for (var depth = 0; depth < 4 && origin is { } uid && !TerminatingOrDeleted(uid); depth++)
        {
            if (TryComp(uid, out CMUGunGameFighterComponent? fighter))
                return rule.Players.TryGetValue(fighter.Mind, out var player) && player.Body == uid ? player : null;

            if (TryComp(uid, out ProjectileComponent? shot) && shot.Shooter is { } shooter)
                origin = shooter;
            else if (TryComp(uid, out ThrownItemComponent? thrown) && thrown.Thrower is { } thrower)
                origin = thrower;
            else if (_containers.TryGetContainingContainer(uid, out var container))
                origin = container.Owner;
            else
                break;
        }
        return null;
    }

    protected override void ActiveTick(EntityUid uid, CMUGunGameRuleComponent rule, GameRuleComponent gameRule, float frameTime)
    {
        if (rule.Spawns.Length == 0 || GameTicker.RunLevel == GameRunLevel.PostRound)
            return;

        if (rule.Winner is { } winner)
        {
            var message = Loc.GetString("cmu-gun-game-winner", ("name", winner));
            ChatManager.DispatchServerAnnouncement(message);
            GameTicker.EndRound(message);
            GameTicker.EndGameRule(uid);
            return;
        }

        UpdateCircle(rule);
        foreach (var player in rule.Players.Values)
        {
            var missing = TerminatingOrDeleted(player.Body);
            if (player.Relocating && !missing && !player.Respawning)
                TryRelocate(rule, player);
            if ((!player.Respawning && !player.Advancing && !missing) || !HasComp<MindComponent>(player.Mind))
                continue;

            var at = player.Respawning || missing ? PickSpawn(rule, player) : _transform.GetMoverCoordinates(player.Body);
            if (at is { } position)
                SpawnStage((uid, rule), player, position);
            else
                WaitForSpawn(rule, player);
        }

        if (Timing.CurTime >= rule.NextRadarScan)
        {
            rule.NextRadarScan = Timing.CurTime + TimeSpan.FromMilliseconds(400);
            ScanRadar(rule);
        }
    }

    // Opponents can be outside the client's visibility set. Send only nearby, anonymous positions.
    internal void ScanRadar(CMUGunGameRuleComponent rule)
    {
        const float range = CMUGunGameRadarComponent.Range;
        var targets = new List<(EntityUid Body, MapCoordinates At)>(rule.Players.Count);
        foreach (var player in rule.Players.Values)
        {
            if (!player.Respawning && !TerminatingOrDeleted(player.Body) && Timing.CurTime >= player.RadarVisibleAt)
                targets.Add((player.Body, _transform.GetMapCoordinates(player.Body)));
        }

        var contacts = new List<Vector2>();
        foreach (var player in rule.Players.Values)
        {
            if (!TryComp(player.Body, out CMUGunGameRadarComponent? radar))
                continue;

            contacts.Clear();
            if (!player.Respawning)
            {
                var at = _transform.GetMapCoordinates(player.Body);
                foreach (var (body, other) in targets)
                {
                    if (body == player.Body || at.MapId != other.MapId ||
                        Vector2.DistanceSquared(at.Position, other.Position) > range * range)
                        continue;
                    contacts.Add(new Vector2(MathF.Round(other.X), MathF.Round(other.Y)));
                }
            }

            if (radar.Contacts.SequenceEqual(contacts))
                continue;
            radar.Contacts = contacts.ToArray();
            Dirty(player.Body, radar);
        }
    }
}
