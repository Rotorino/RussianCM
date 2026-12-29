using System.Linq;
using System.Numerics;
using Content.Client._RMC14.RoundEnd;
using Content.Client.CMU14.Lobby;
using Content.Client.CMU14.Round.GunGame;
using Content.Client.Lobby.UI;
using Content.Client.RoundEnd;
using Content.Client.UserInterface.Systems.Ghost.Widgets;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Round;
using Content.Server.CMU14.Round.GunGame;
using Content.Server.GameTicking;
using Content.Server.Ghost;
using Content.Server.NPC.HTN;
using Content.Shared._RMC14.TacticalMap;
using Content.Shared._RMC14.Weapons.Ranged;
using Content.Shared._RMC14.Weapons.Ranged.IFF;
using Content.Shared._RMC14.Weapons.Ranged.Whitelist;
using Content.Shared._RMC14.Xenonids;
using Content.Shared._RMC14.Xenonids.Evolution;
using Content.Shared._RMC14.Xenonids.Hive;
using Content.Shared.CCVar;
using Content.Shared.CMU14.Round.GunGame;
using Content.Shared.CMU14.Threats.Mobs.Biomorph;
using Content.Shared.CMU14.Threats.Mobs.Wendigo.Pack;
using Content.Shared.CMU14.util;
using Content.Shared.Containers.ItemSlots;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.Shared.GameTicking;
using Content.Shared.Ghost.Components;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Inventory;
using Content.Shared.Mind;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Systems;
using Content.Shared.Preferences;
using Content.Shared.Roles;
using Content.Shared.Roles.Components;
using Content.Shared.Storage;
using Content.Shared.Weapons.Ranged.Systems;
using Robust.Client.GameObjects;
using Robust.Client.UserInterface;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.Configuration;
using Robust.Shared.ContentPack;
using Robust.Shared.Map;
using Robust.Shared.Prototypes;
using Robust.Shared.Serialization.Manager;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.Round;

public sealed class CMUGunGameTestLateJoin : GameTest
{
    public override PoolSettings PoolSettings => new() { Dirty = true, InLobby = true };

    private System.Action? _restorePreset;

    private void SetArena(GameTicker ticker)
    {
        // Use a fixed, compact planet so the join tests don't depend on the size of a random map's initial state.
        var preset = Server.ResolveDependency<ISerializationManager>()
            .CreateCopy(ticker.FindGamePreset("CMUGunGame")!, notNullableOverride: true);
        preset.SupportedPlanets = ["CMUPlanetFortMcNeil"];
        // A round restart alone can leave the armory selected for the next test on this pair.
        var previous = ticker.Preset;
        var decoy = ticker.Decoy;
        var countdown = ticker.ResetCountdown;
        _restorePreset = () =>
        {
            ticker.SetGamePreset(previous, decoy: decoy);
            ticker.ResetCountdown = countdown;
        };
        ticker.SetGamePreset(preset);
    }

    [TearDown]
    public async Task RestorePreset()
    {
        if (_restorePreset is { } restore)
            await Server.WaitPost(restore);
    }

    [TestCase(false), TestCase(true), CancelAfter(300000)]
    public async Task FullRimKeepsAnObserverViewUntilASpawnOpens(bool readyAtStart)
    {
        var ticker = Server.System<GameTicker>();
        var minds = Server.System<SharedMindSystem>();
        CMUGunGameRuleComponent rule = default!;
        CMUGunGamePlayer waiting = default!;
        EntityUid blocker = default;
        await Server.WaitAssertion(() =>
        {
            SetArena(ticker);
            ticker.ToggleReady(ServerSession!, readyAtStart);
            ticker.StartRound(true);
            rule = SEntMan.EntityQuery<CMUGunGameRuleComponent>().Single();
            // Fill a bounded part of the actual arena without creating a full inventory for every opponent.
            var rim = rule.Spawns.SelectMany(band => band).Take(100).ToList();
            rule.Spawns = [rim];
            foreach (var at in rim)
            {
                blocker = SSpawnAtPosition(null, at);
                rule.Players.Add(blocker, new CMUGunGamePlayer(blocker, "Occupant", default) { Body = blocker });
            }

            if (readyAtStart)
            {
                var fighter = rule.Players[minds.GetMind(ServerSession!.UserId)!.Value];
                Assert.That(ServerSession.AttachedEntity, Is.EqualTo(fighter.Body));
                Server.System<MobStateSystem>().ChangeMobState(fighter.Body, MobState.Dead, origin: fighter.Body);
            }
            else
                ticker.MakeJoinGame(ServerSession!, EntityUid.Invalid);

            Assert.That(ticker.UserHasJoinedGame(ServerSession!), Is.True);
            waiting = rule.Players[minds.GetMind(ServerSession!.UserId)!.Value];
            Assert.That(waiting.Respawning, Is.True);
        });

        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() => Assert.That(SEntMan.HasComponent<GhostComponent>(ServerSession!.AttachedEntity), Is.True));
        await Client.WaitAssertion(() =>
        {
            var view = Client.ResolveDependency<Robust.Client.Player.IPlayerManager>().LocalEntity;
            Assert.That(CEntMan.HasComponent<GhostComponent>(view), Is.True);
        });
        await Server.WaitPost(() =>
        {
            rule.Players.Remove(blocker);
            SEntMan.DeleteEntity(blocker);
        });
        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() =>
        {
            Assert.That(waiting.Respawning, Is.False);
            Assert.That(ServerSession!.AttachedEntity, Is.EqualTo(waiting.Body));
            Assert.That(SComp<CMUGunGameComponent>(waiting.Body).Level, Is.EqualTo(1));
        });
        await Client.WaitAssertion(() =>
        {
            var view = Client.ResolveDependency<Robust.Client.Player.IPlayerManager>().LocalEntity;
            Assert.That(CEntMan.HasComponent<CMUGunGameComponent>(view), Is.True);
        });
    }

    [TestCase(false), TestCase(true), CancelAfter(300000)]
    public async Task JoinFromArmory(bool observeFirst)
    {
        var ticker = Server.System<GameTicker>();
        var look = new CMUGunGameLook { Hair = new(5, new CMUGunGameTint(80, 125, 200)) };
        await Server.WaitAssertion(() =>
        {
            var config = Server.ResolveDependency<IConfigurationManager>();
            config.SetCVar(CCVars.OocEnableDuringRound, false);
            config.SetCVar(CCVars.OocEnabled, true);
            SetArena(ticker);
            ticker.StartRound(true);
            Assert.That(ticker.RunLevel, Is.EqualTo(GameRunLevel.InRound));
            Assert.That(config.GetCVar(CCVars.OocEnabled), Is.True);
            Assert.That(config.GetCVar(CCVars.OocEnableDuringRound), Is.False, "Other presets keep their OOC policy.");
            Assert.That(ticker.PlayerGameStatuses[ServerSession!.UserId], Is.EqualTo(PlayerGameStatus.NotReadyToPlay));
        });
        await Pair.RunSeconds(1);
        await Client.WaitAssertion(() =>
        {
            var system = Client.System<CMUGunGameLookSystem>();
            system.Join(look with { Hair = new(255) });
        });
        await Pair.RunSeconds(0.5f);
        await Server.WaitAssertion(() =>
            Assert.That(SEntMan.EntityQuery<CMUGunGameRuleComponent>().Single().Players, Is.Empty));
        await Client.WaitAssertion(() =>
        {
            var lobby = (LobbyGui) Client.ResolveDependency<IUserInterfaceManager>().ActiveScreen!;
            Assert.That(lobby.JoinRoundButton.Visible, Is.True);
            Assert.That(lobby.JoinRoundButton.Disabled, Is.False);
            Assert.That(lobby.JoinRoundButton.Text, Is.EqualTo(Loc.GetString("cmu-gun-game-join")));
            var panel = lobby.Lineup.FindControl<CMUGunGameLobbyPanel>("GunGame");
            Assert.That(panel.VisibleInTree, Is.True);
            panel.SelectSlot(7);
            panel.ChooseStyle(5);
            panel.Paint(look.Hair.Color, true);
            if (!observeFirst)
                lobby.Lineup.JoinGunGame();
        });
        await Pair.RunSeconds(1);
        if (observeFirst)
        {
            await Server.WaitPost(() => ticker.JoinAsObserver(ServerSession!));
            await Pair.RunSeconds(1);
            await JoinFromGhostToolbar();
        }
        await Server.WaitAssertion(() =>
        {
            var player = SEntMan.EntityQuery<CMUGunGameRuleComponent>().Single().Players.Values.Single();
            Assert.That(ServerSession!.AttachedEntity, Is.EqualTo(player.Body));
            Assert.That(ticker.PlayerGameStatuses[ServerSession.UserId], Is.EqualTo(PlayerGameStatus.JoinedGame));
            Assert.That(SComp<CMUGunGameComponent>(player.Body).Level, Is.EqualTo(1));
            Assert.That(SComp<CMUGunGameOutfitComponent>(player.Body).Look, Is.EqualTo(look));
            Assert.That(Server.System<SharedRoleSystem>().MindHasRole<ObserverRoleComponent>(player.Mind), Is.False);
        });

        if (!observeFirst)
            return;

        await Server.WaitPost(() =>
        {
            var player = SEntMan.EntityQuery<CMUGunGameRuleComponent>().Single().Players.Values.Single();
            player.Stage = 1;
            player.Advancing = true;
        });
        await Pair.RunSeconds(1);
        var original = EntityUid.Invalid;
        EntityUid? weapon = null;
        await Server.WaitAssertion(() =>
        {
            var player = SEntMan.EntityQuery<CMUGunGameRuleComponent>().Single().Players.Values.Single();
            original = player.Body;
            weapon = player.Weapon;
            Assert.That(SComp<CMUGunGameComponent>(original).Level, Is.EqualTo(2));
            Assert.That(Server.System<GhostSystem>().OnGhostAttempt(player.Mind, false), Is.True);
        });
        await Pair.RunSeconds(1);
        await JoinFromGhostToolbar();
        await Server.WaitAssertion(() =>
        {
            var player = SEntMan.EntityQuery<CMUGunGameRuleComponent>().Single().Players.Values.Single();
            Assert.That(ServerSession!.AttachedEntity, Is.EqualTo(original));
            Assert.That(player.Body, Is.EqualTo(original));
            Assert.That(player.Weapon, Is.EqualTo(weapon));
            Assert.That(SComp<CMUGunGameComponent>(original).Level, Is.EqualTo(2));
        });
    }

    private async Task JoinFromGhostToolbar()
    {
        await Server.WaitAssertion(() => Assert.That(SEntMan.HasComponent<GhostComponent>(ServerSession!.AttachedEntity)));
        await Client.WaitAssertion(() =>
        {
            var gui = Client.ResolveDependency<IUserInterfaceManager>().GetActiveUIWidgetOrNull<GhostGui>();
            Assert.That(gui?.VisibleInTree, Is.True);
            var join = gui!.FindControl<Button>("LateJoinButton");
            Assert.That(join.Text, Is.EqualTo(Loc.GetString("cmu-gun-game-join")));
            Assert.That(join.Disabled, Is.False);
            CEntMan.EntityNetManager.SendSystemNetworkMessage(new TickerJoinLobbyEvent());
            CEntMan.EntityNetManager.SendSystemNetworkMessage(new TickerJoinLobbyEvent());
        });
        await Pair.RunSeconds(1);
    }
}

public sealed class CMUGunGameTest : GameTest
{
    private static readonly EntProtoId Rule = "CMUGunGameRule";
    public override PoolSettings PoolSettings => new() { Dirty = true, Connected = true, DummyTicker = false };

    [Test, CancelAfter(240000)]
    public async Task CritAdvancesInPlaceAndCircleOnlyMovesOutsiders()
    {
        static CMUGunGameTint Tint(int index) => CMUGunGameTint.From(CMUGunGameStyles.Palette[index].Tint);
        var look = new CMUGunGameLook(new(62, new CMUGunGameTint(23, 88, 212)), new(60, Tint(23)),
            new(58, Tint(11)), new(54, Tint(17)), new(52, Tint(22)), new(53, Tint(18)), new(41, Tint(12)), Tint(25),
            new(62, Tint(21)));
        Assert.That(look.IsValid);
        Assert.That((look with { Head = new(255) }).IsValid, Is.False);
        Assert.That((look with { Gloves = new(42) }).IsValid, Is.False);
        Assert.That(Color.ToHsv((look with { Xeno = new CMUGunGameTint(0, 0, 0) }).XenoColor).Z,
            Is.GreaterThanOrEqualTo(0.69f));
        var data = new VirtualWritableDirProvider();
        var storage = new CMUGunGameWardrobe(data);
        for (var i = 0; i < 6; i++)
        {
            var outfit = new CMUGunGameWardrobe.Outfit($"Kit {i}", look);
            Assert.That(storage.Write(i, outfit));
            Assert.That(new CMUGunGameWardrobe(data).Read(i), Is.EqualTo(outfit));
        }
        Assert.That(storage.Write(2, null));
        Assert.That(storage.Read(2), Is.Null);
        var legacyFile = new ResPath("/cmu-gun-game-outfit-0.txt");
        Assert.That(data.TryReadAllText(legacyFile, out var contents));
        var legacy = contents!.Split('\n').ToList();
        legacy.RemoveAt(8);
        data.WriteAllText(legacyFile, string.Join("\n", legacy));
        Assert.That(storage.Read(0)!.Look, Is.EqualTo(look with { Hair = default }));
        await Client.WaitAssertion(() =>
        {
            var music = Client.System<CMUGunGameMusicSystem>();
            var playlist = music.BuildQueue();
            Assert.That(playlist.Count, Is.GreaterThan(1));
            Assert.That(playlist.Select(song => song.ID), Is.Unique);
            music.Open();
            using var hud = new LayoutContainer();
            var button = new Button { Text = Loc.GetString("cmu-gun-game-music"), Visible = false };
            hud.AddChild(button);
            LayoutContainer.SetAnchorPreset(button, LayoutContainer.LayoutPreset.TopRight);
            LayoutContainer.SetGrowHorizontal(button, LayoutContainer.GrowDirection.Begin);
            var layouts = new[] { (800, 1f, 0, 0), (1100, 1.25f, 0, 96), (1920, 2f, 140, 36) };
            foreach (var (width, scale, padX, padY) in layouts)
            {
                var panelRect = UIBox2i.FromDimensions(25, 48, width, (int) (600 * scale));
                var world = new UIBox2i(panelRect.Left + padX, panelRect.Top + padY,
                    panelRect.Right - padX, panelRect.Bottom - padY);
                var radar = CMUGunGameOverlay.GetRadarBounds(world);
                music.PositionSoundtrack(button, radar, panelRect, scale);
                var size = new Vector2(width / scale, 600);
                hud.Measure(size);
                hud.Arrange(new UIBox2(Vector2.Zero, size));
                Assert.That(button.Visible, Is.True);
                Assert.That(panelRect.Top + button.Position.Y * scale, Is.GreaterThan(radar.Bottom));
                Assert.That(panelRect.Left + (button.Position.X + button.Size.X) * scale, Is.EqualTo(radar.Right).Within(1));
            }
            using var panel = new CMUGunGameLobbyPanel();
            panel.SetActive(true);
            var gear = panel.FindControl<BoxContainer>("Gear");
            var saved = panel.FindControl<GridContainer>("Saved");
            var wheel = panel.FindControl<CMUGunGameColorWheel>("Wheel");
            var dyes = panel.FindControl<GridContainer>("Dyes");
            var catalog = panel.FindControl<GridContainer>("Catalog");
            Assert.That(gear.ChildCount, Is.EqualTo(8));
            Assert.That(saved.ChildCount, Is.EqualTo(6));
            Assert.That(dyes.ChildCount, Is.EqualTo(28));
            var count = 0;
            for (var slot = 0; slot < gear.ChildCount; slot++)
            {
                panel.SelectSlot(slot);
                for (var page = 0; page < (slot == 5 ? 2 : 3); page++)
                {
                    panel.ShowPage(page);
                    var visible = catalog.Children.Cast<CMUGunGameArmoryTile>().Where(t => t.Visible).ToArray();
                    Assert.That(visible, Is.Not.Empty);
                    foreach (var item in visible)
                        Assert.That(item.Icon == null, Is.EqualTo(item.ToolTip == Loc.GetString("cmu-gun-game-look-none")),
                            $"Unexpected thumbnail for {item.ToolTip} in slot {slot} on page {page}.");
                    count += visible.Length;
                }
                panel.ChooseStyle(1);
                panel.Paint(CMUGunGameStyles.Palette[slot + 14].Tint, true);
            }
            Assert.That(count, Is.EqualTo(476));
            Assert.That(panel.Look.Hair.Tint, Is.EqualTo(Tint(21)));
            panel.SetTarget(true);
            panel.Paint(new Color(23, 88, 212), true);
            Assert.That(panel.Look.Xeno, Is.EqualTo(look.Uniform.Tint));
            Assert.That(panel.Look.Uniform.Tint, Is.EqualTo(Tint(14)));
            panel.SelectSlot(0);
            Assert.That(((CMUGunGameArmoryTile) catalog.GetChild(1)).Selected, Is.True);
            Assert.That(((CMUGunGameArmoryTile) dyes.GetChild(14)).Selected, Is.True);
            Assert.That(((CMUGunGameArmoryTile) dyes.GetChild(20)).Selected, Is.False);
            foreach (var size in new[] { new Vector2(1360, 770), new Vector2(800, 500), new Vector2(480, 400) })
            {
                panel.Measure(size);
                panel.Arrange(new UIBox2(Vector2.Zero, size));
                Assert.That(panel.Size.X, Is.LessThanOrEqualTo(Math.Min(size.X, 1050)));
                Assert.That(panel.FindControl<SpriteView>("Marine").Size.Y, Is.GreaterThanOrEqualTo(168));
                Assert.That(wheel.Size.Y, Is.GreaterThanOrEqualTo(180));
                foreach (var options in new[] { catalog, dyes })
                {
                    foreach (var tile in options.Children)
                    {
                        Assert.That(tile.Size.X, Is.GreaterThanOrEqualTo(options == catalog ? 40 : 20));
                        Assert.That(tile.Position.X + tile.Size.X, Is.LessThanOrEqualTo(options.Size.X + 1));
                    }
                }
            }
            panel.SetActive(false);
            var preview = CSpawn("CMMobHuman");
            var visuals = Client.System<CMUGunGameLookSystem>();
            var sprites = Client.System<SpriteSystem>();
            visuals.Apply(preview, look);
            foreach (var slot in new[] { "jumpsuit", "head", "outerClothing", "mask", "eyes", "shoes", "gloves", "hair" })
                Assert.That(sprites.LayerMapTryGet(preview, $"CMUGunGame-{slot}", out _, false), Is.True, slot);
            Assert.That(sprites.LayerMapTryGet(preview, "CMUGunGame-jumpsuit", out var layer, false));
            Assert.That(sprites.LayerMapTryGet(preview, "CMUGunGame-hair", out var hair, false));
            Assert.That(sprites.TryGetLayer(preview, hair, out var hairLayer, false));
            Assert.That(hairLayer!.Color, Is.EqualTo(look.Hair.Color));
            Assert.That(sprites.TryGetLayer(preview, layer, out var uniform, false));
            Assert.That(uniform!.Color, Is.EqualTo(look.Uniform.Color));
            visuals.Apply(preview, default);
            Assert.That(sprites.LayerMapTryGet(preview, "CMUGunGame-hair", out _, false), Is.False);
            Assert.That(sprites.LayerMapTryGet(preview, "CMUGunGame-head", out _, false), Is.False);
        });

        var map = await Pair.CreateTestMap();
        var ticker = Server.System<GameTicker>();
        var system = Server.System<CMUGunGameRuleSystem>();
        var state = Server.System<MobStateSystem>();
        var transform = Server.System<SharedTransformSystem>();
        var minds = Server.System<SharedMindSystem>();
        CMUGunGameRuleComponent rule = default!;
        CMUGunGameStage[] order = [];
        CMUGunGamePlayer attacker = default!, victim = default!;
        CMUGunGameRuleComponent remainder = default!;
        EntityUid extra = default;
        CMUGunGamePlayer tester = default!;
        var crowd = new List<CMUGunGamePlayer>();
        EntityCoordinates original = default;
        await Server.WaitAssertion(() =>
        {
            var preset = ticker.FindGamePreset("gungame")!;
            Assert.That(preset.ShowInVote, Is.False);
            var round = Server.System<AuRoundSystem>();
            round.SelectGunGamePlanet(preset);
            var maps = GamePlanetPoolPrototype.ExpandPlanetIds(SProtoMan, preset.PlanetPool, preset.SupportedPlanets);
            Assert.That(maps, Does.Contain(round.GetSelectedPlanetId()));

            var tiles = new List<(Vector2i, Tile)>();
            // Keep both circles and their surrounding spawn areas on solid ground, with no overlap.
            const int extent = 56;
            const int separation = 2 * extent + 1;
            for (var x = -extent; x <= separation + extent; x++)
            for (var y = -extent; y <= extent; y++)
                tiles.Add((new Vector2i(x, y), map.Tile.Tile));
            Server.System<SharedMapSystem>().SetTiles(map.Grid, tiles);
            SSpawnAtPosition("WallSolid", TileAt(10, 9));
            SSpawnAtPosition("CMSpawnPointSurvivor", new EntityCoordinates(map.Grid, 0.5f, 0.5f));
            SSpawnAtPosition("CMSpawnPointSurvivor", new EntityCoordinates(map.Grid, separation + 0.5f, 0.5f));
            var uid = ticker.AddGameRule(Rule);
            rule = SComp<CMUGunGameRuleComponent>(uid);
            var configured = rule.Pistols.Concat(rule.Weapons).Concat(rule.Threats).Concat(rule.Xenos).ToArray();
            Assert.That(ticker.StartGameRule(uid), Is.True);
            order = rule.Stages.ToArray();
            Assert.That(rule.Pistols.Count, Is.GreaterThan(1));
            Assert.That(rule.Threats.Count, Is.GreaterThan(4));
            Assert.That(configured.Select(s => (s.Weapon ?? s.Body).Id), Is.Unique);
            foreach (var xeno in rule.Xenos)
            {
                var lineage = SProtoMan.EnumerateAllParents<EntityPrototype>(xeno.Body.Id, includeSelf: true);
                Assert.That(lineage.Select(p => p.id), Does.Not.Contain("RMCXenoRavagerBase"), xeno.Body.Id);
            }
            var finales = new HashSet<CMUGunGameStage>();
            CheckRoll(order);
            for (var i = 0; i < 100; i++)
                CheckRoll(system.RollLadder(rule));
            Assert.That(finales.Count, Is.GreaterThan(1), "The final xeno should vary across rounds.");

            void CheckRoll(IReadOnlyList<CMUGunGameStage> roll)
            {
                Assert.That(roll.Count, Is.EqualTo(32));
                Assert.That(rule.Pistols, Does.Contain(roll[0]));
                Assert.That(rule.Xenos, Does.Contain(roll[^1]));
                finales.Add(roll[^1]);
                Assert.That(roll, Is.SubsetOf(configured));
                Assert.That(roll.Select(s => (s.Weapon ?? s.Body).Id), Is.Unique);
                Assert.That(roll.Count(s => s.Weapon != null), Is.EqualTo(24));
                Assert.That(roll.Count(rule.Threats.Contains), Is.EqualTo(4));
                Assert.That(roll.Count(rule.Xenos.Contains), Is.EqualTo(4));
                for (var i = 1; i < roll.Count; i++)
                    Assert.That(roll[i].Weapon != null || roll[i - 1].Weapon != null, Is.True);
            }

            system.PrepareArena(rule, map.MapId);
            Assert.That(rule.Radius, Is.EqualTo(32));
            Assert.That(rule.SpawnOffset, Is.EqualTo(6));
            Assert.That(rule.SpawnSpacing, Is.EqualTo(6));
            var second = minds.CreateMind(null).Owner;
            system.JoinMind((uid, rule), second, "Second", look);
            var join = new PlayerBeforeSpawnEvent(ServerSession!, HumanoidCharacterProfile.DefaultWithSpecies().WithName("First"),
                null, true, EntityUid.Invalid);
            SEntMan.EventBus.RaiseEvent(EventSource.Local, join);
            Assert.That(join.Handled, Is.True);
            var first = minds.GetMind(ServerSession!.UserId)!.Value;
            attacker = rule.Players[first];
            victim = rule.Players[second];
            CheckRadar();
            Assert.That(SComp<CMUGunGameOutfitComponent>(victim.Body).Look, Is.EqualTo(look));

            // Exercise every unselected prototype without drawing a second random subset.
            extra = ticker.AddGameRule(Rule);
            remainder = SComp<CMUGunGameRuleComponent>(extra);
            Assert.That(ticker.StartGameRule(extra), Is.True);
            remainder.Stages = [order[0], .. configured.Except(order)];
            system.PrepareArena(remainder, map.MapId);
            var third = minds.CreateMind(null).Owner;
            system.JoinMind((extra, remainder), third, "Tester", look);
            tester = remainder.Players[third];
            original = transform.GetMoverCoordinates(attacker.Body);
            Assert.That(Vector2.Distance(original.Position, rule.Center.Position), Is.InRange(38f, 39f));
            CheckStage(0);
            Server.System<DamageableSystem>().TryChangeDamage(attacker.Body,
                new DamageSpecifier { DamageDict = { ["Blunt"] = 10 } }, ignoreResistances: true);
            Assert.That(Server.System<MobThresholdSystem>().TryGetThresholdForState(victim.Body,
                MobState.Critical, out var crit), Is.True);
            Server.System<DamageableSystem>().TryChangeDamage(victim.Body,
                new DamageSpecifier { DamageDict = { ["Blunt"] = crit!.Value + 5 } },
                ignoreResistances: true, origin: attacker.Weapon);
            Assert.That(attacker.Stage, Is.EqualTo(1), "The critical hit should advance the attacker immediately.");
        });

        await Pair.RunSeconds(1.2f);
        await Client.WaitAssertion(() =>
        {
            var uid = Client.ResolveDependency<Robust.Client.Player.IPlayerManager>().LocalEntity;
            Assert.That(uid, Is.Not.Null);
            var hud = CEntMan.GetComponent<CMUGunGameComponent>(uid!.Value);
            Assert.That(hud.Radius, Is.EqualTo(32));
            Assert.That(hud.Leader, Is.EqualTo("First"));
            Assert.That(hud.LeaderLevel, Is.EqualTo(2));
            var advance = Client.System<CMUGunGameHudSystem>().Recent.Single();
            Assert.That(advance.Text, Does.Contain("First").And.Contain(hud.Stage));
            Assert.That(advance.Until - CGameTiming.CurTime, Is.InRange(TimeSpan.FromSeconds(4), TimeSpan.FromSeconds(6)));
        });
        await Server.WaitAssertion(() =>
        {
            CheckStage(1);
            Assert.That(transform.GetMoverCoordinates(attacker.Body), Is.EqualTo(original));
            Assert.That(Server.System<DamageableSystem>().GetTotalDamage(attacker.Body).Int(), Is.Zero);
            Assert.That(victim.Stage, Is.Zero);
            Assert.That(SComp<CMUGunGameOutfitComponent>(victim.Body).Look, Is.EqualTo(look));
            Assert.That(state.IsAlive(victim.Body), Is.True);
            CheckSightlines();
            // Populate a single tick without constructing 48 additional full inventories.
            for (var i = 0; i < 48; i++)
            {
                var entrant = new CMUGunGamePlayer(EntityUid.Invalid, "Incoming", default);
                var at = system.PickSpawn(rule, entrant);
                Assert.That(at, Is.Not.Null);
                var body = SSpawnAtPosition(null, at!.Value);
                var player = new CMUGunGamePlayer(body, $"Crowd {i}", default) { Body = body };
                rule.Players.Add(body, player);
                crowd.Add(player);
            }
            CheckSpacing();
            // The second stage can be a Wendigo or biomorph, which skips critical entirely.
            state.ChangeMobState(attacker.Body, MobState.Dead, origin: attacker.Body);
            rule.NextMove = SGameTiming.CurTime;
        });

        await Pair.RunTicksSync(2);
        EntityCoordinates inside = default;
        await Server.WaitAssertion(() =>
        {
            CheckStage(1);
            Assert.That(rule.RelocateAt, Is.Not.Null);
            var hud = SComp<CMUGunGameComponent>(attacker.Body);
            Assert.That(hud.RelocateAt, Is.EqualTo(rule.RelocateAt));
            Assert.That(hud.PreviousGridCenter, Is.Not.EqualTo(hud.GridCenter));
            Assert.That(CMUGunGameRings.Progress(hud, rule.RelocateAt!.Value - hud.MoveDuration / 2), Is.EqualTo(0.5f));
            Assert.That(hud.Leader, Is.EqualTo("First"));
            Assert.That(hud.LeaderLevel, Is.EqualTo(2));
            Assert.That(Vector2.Distance(transform.GetMoverCoordinates(victim.Body).Position, rule.Center.Position),
                Is.GreaterThan(rule.Radius), "Survivors have until the countdown expires.");
            inside = rule.Center;
            transform.SetCoordinates(attacker.Body, inside);
            CheckChangedGround();
            rule.RelocateAt = SGameTiming.CurTime;
        });

        await Pair.RunTicksSync(2);
        await Server.WaitAssertion(() =>
        {
            Assert.That(transform.GetMoverCoordinates(attacker.Body), Is.EqualTo(inside));
            CheckSpacing();
            foreach (var player in crowd)
                rule.Players.Remove(player.Mind);
            Assert.That(rule.RelocateAt, Is.Null);
            state.ChangeMobState(attacker.Body, MobState.Dead, origin: victim.Body);
        });
        await Pair.RunTicksSync(2);
        await Server.WaitAssertion(() =>
        {
            CheckStage(1);
            Assert.That(victim.Stage, Is.EqualTo(attacker.Stage));
            Assert.That(SComp<CMUGunGameComponent>(victim.Body).Leader, Is.EqualTo("First"));
            Assert.That(SComp<CMUGunGameComponent>(victim.Body).Stage,
                Is.EqualTo(SComp<CMUGunGameComponent>(attacker.Body).Stage));
            tester.Stage = 1;
            tester.Advancing = true;
        });
        await Pair.RunTicksSync(2);

        for (var level = 1; level < remainder.Stages.Count; level++)
        {
            await Server.WaitAssertion(() =>
            {
                CheckBody(tester, remainder.Stages[level]);
                if (level + 1 < remainder.Stages.Count)
                {
                    tester.Stage++;
                    tester.Advancing = true;
                }
                else
                    ticker.EndGameRule(extra);
            });
            await Pair.RunTicksSync(2);
        }

        for (var level = 1; level < rule.Stages.Count; level++)
        {
            await Server.WaitAssertion(() =>
            {
                CheckStage(level);
                Assert.That(rule.Winner, Is.Null);
                state.ChangeMobState(victim.Body, MobState.Critical, origin: attacker.Body);
                state.ChangeMobState(victim.Body, MobState.Dead, origin: attacker.Body);
            });
            await Pair.RunTicksSync(2);
        }
        await Client.WaitAssertion(() => Assert.That(Client.System<CMUGunGameHudSystem>().Recent, Has.Count.EqualTo(3)));
        await Server.WaitAssertion(() =>
        {
            Assert.That(rule.Winner, Is.EqualTo("First"));
            Assert.That(ticker.RunLevel, Is.EqualTo(GameRunLevel.PostRound));
        });

        // GunGame ends the round. Close its dialogs before the pool reuses this client.
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var windows = Client.ResolveDependency<IUserInterfaceManager>().WindowRoot.Children;
            windows.OfType<NoEorgPopup>().SingleOrDefault()?.Close();
            windows.OfType<RoundEndSummaryWindow>().SingleOrDefault()?.Close();
            Assert.That(windows.Any(window => window is NoEorgPopup or RoundEndSummaryWindow), Is.False);
        });

        EntityCoordinates TileAt(int x, int y) => new(map.Grid, x + 0.5f, y + 0.5f);

        void CheckRadar()
        {
            var radar = SComp<CMUGunGameRadarComponent>(attacker.Body);
            var from = transform.GetMoverCoordinates(attacker.Body);
            var to = transform.GetMoverCoordinates(victim.Body);
            var grace = victim.RadarVisibleAt;
            Assert.That(grace, Is.EqualTo(SGameTiming.CurTime + TimeSpan.FromSeconds(4)));
            transform.SetCoordinates(attacker.Body, TileAt(10, 5));
            transform.SetCoordinates(victim.Body, TileAt(10, 14));
            system.ScanRadar(rule);
            Assert.That(radar.Contacts, Is.Empty, "A new spawn should be hidden.");
            victim.RadarVisibleAt = SGameTiming.CurTime;
            system.ScanRadar(rule);
            Assert.That(radar.Contacts, Has.Length.EqualTo(1), "A wall should not block radar.");
            transform.SetCoordinates(victim.Body, TileAt(10, 26));
            system.ScanRadar(rule);
            Assert.That(radar.Contacts, Is.Empty, "Outside radar range.");
            transform.SetCoordinates(victim.Body, to);
            transform.SetCoordinates(attacker.Body, from);
            victim.RadarVisibleAt = grace;
        }

        void CheckChangedGround()
        {
            // Change known spawn tiles after the arena has been selected, just before teleportation.
            var maps = Server.System<SharedMapSystem>();
            var definitions = Server.ResolveDependency<ITileDefinitionManager>();
            var checks = new CMUGunGameRuleComponent { Center = inside };
            var x = (int) MathF.Floor(inside.Position.X) + 38;
            var safe = TileAt(x, 6);
            var hazards = new List<EntityCoordinates>();
            foreach (var id in new[] { "CMUFloorCharonsCrucibleHotLava", "RMCVoid", "RMCFloorEmpty", null })
            {
                var at = new Vector2i(x, hazards.Count);
                Assert.That(rule.Spawns[0], Does.Contain(TileAt(at.X, at.Y)));
                maps.SetTile(map.Grid, at, id == null ? Tile.Empty : new Tile(definitions[id].TileId));
                hazards.Add(TileAt(at.X, at.Y));
            }
            var fire = TileAt(x, 4);
            SSpawnAtPosition("RMCTileFire", fire);
            hazards.Add(fire);
            checks.Spawns = [hazards, [safe]];
            Assert.That(system.PickSpawn(checks, victim), Is.EqualTo(safe));
        }

        void CheckSightlines()
        {
            var sample = new CMUGunGameRuleComponent { Center = TileAt(0, 0) };
            foreach (var at in new[] { TileAt(10, 5), TileAt(25, 5) })
            {
                var body = SSpawnAtPosition(null, at);
                sample.Players.Add(body, new CMUGunGamePlayer(body, "Observer", default) { Body = body });
            }
            var tooClose = TileAt(15, 5);
            var exposed = TileAt(18, 5);
            var oneObserver = TileAt(10, -1);
            var hidden = TileAt(10, 14);
            sample.Spawns = [[tooClose], [exposed], [oneObserver], [hidden]];
            Assert.That(system.PickSpawn(sample, attacker), Is.EqualTo(hidden), "A wall blocks sight.");
            sample.Spawns = [[tooClose], [exposed], [oneObserver]];
            Assert.That(system.PickSpawn(sample, attacker), Is.EqualTo(oneObserver), "Prefer one observer to two.");
            sample.Spawns = [[TileAt(11, 5)], [tooClose], [TileAt(12, 5)]];
            Assert.That(system.PickSpawn(sample, attacker), Is.EqualTo(tooClose), "Use the largest gap when crowded.");
            sample.Spawns = [[TileAt(10, 9)], [TileAt(11, 5)]];
            Assert.That(system.PickSpawn(sample, attacker), Is.EqualTo(TileAt(11, 5)), "The larger gap is a wall.");
            sample.Spawns = [[TileAt(10, 5), TileAt(25, 5)]];
            Assert.That(system.PickSpawn(sample, attacker), Is.Null, "Never stack players on a full rim.");
        }

        void CheckSpacing()
        {
            var positions = new List<Vector2> { transform.GetMoverCoordinates(attacker.Body).Position };
            foreach (var player in crowd.Append(victim))
            {
                var position = transform.GetMoverCoordinates(player.Body).Position;
                Assert.That(Vector2.Distance(position, rule.Center.Position), Is.InRange(38f, 56f));
                Assert.That(positions.Min(other => Vector2.Distance(other, position)), Is.GreaterThanOrEqualTo(6f));
                positions.Add(position);
            }
        }

        void CheckStage(int index)
        {
            Assert.That(rule.Stages, Is.EqualTo(order), "Joining, respawning and moving the circle must preserve the roll.");
            Assert.That(attacker.Stage, Is.EqualTo(index));
            Assert.That(ServerSession!.AttachedEntity, Is.EqualTo(attacker.Body));
            Assert.That(SComp<CMUGunGameComponent>(attacker.Body).Level, Is.EqualTo(index + 1));
            CheckBody(attacker, order[index]);
        }

        void CheckBody(CMUGunGamePlayer player, CMUGunGameStage stage)
        {
            var body = player.Body;
            Assert.That(SEntMan.HasComponent<TacticalMapUserComponent>(body));
            Assert.That(Server.System<SharedXenoHiveSystem>().HasHive(body), Is.False);
            Assert.That(SEntMan.HasComponent<XenoEvolutionComponent>(body), Is.False);
            Assert.That(SEntMan.HasComponent<XenoComponent>(body), Is.EqualTo(rule.Xenos.Contains(stage)), stage.Body.Id);
            Assert.That(SEntMan.HasComponent<HTNComponent>(body), Is.False);
            Assert.That(SEntMan.HasComponent<BiomorphComponent>(body), Is.False);
            Assert.That(SEntMan.HasComponent<CMUWendigoPackComponent>(body), Is.False);
            Assert.That(SComp<MetaDataComponent>(body).EntityPrototype!.ID, Is.EqualTo(stage.Body.Id));
            if (SEntMan.HasComponent<XenoComponent>(body))
            {
                Assert.That(Server.System<SharedAppearanceSystem>().TryGetData(body, XenoHiveVisuals.Color, out Color tint));
                Assert.That(tint, Is.EqualTo(player.Look.XenoColor));
            }
            if (stage.Weapon == null)
                return;
            Assert.That(SComp<CMUGunGameOutfitComponent>(body).Look, Is.EqualTo(player.Look));
            var inventory = Server.System<InventorySystem>();
            foreach (var slot in new[] { "jumpsuit", "head", "outerClothing", "mask", "eyes", "shoes", "gloves" })
                Assert.That(inventory.TryGetSlotEntity(body, slot, out _), Is.False, slot);
            Assert.That(Server.System<SharedHandsSystem>().TryGetActiveItem(body, out var gun), Is.True);
            Assert.That(gun, Is.EqualTo(player.Weapon));
            Assert.That(SComp<MetaDataComponent>(gun!.Value).EntityPrototype!.ID, Is.EqualTo(stage.Weapon?.Id));
            if (SEntMan.TryGetComponent<GunIFFComponent>(gun.Value, out var iff))
                Assert.That(iff.Enabled, Is.False, stage.Weapon?.Id);
            Assert.That(SEntMan.HasComponent<GunIDLockComponent>(gun.Value), Is.False, stage.Weapon?.Id);
            Assert.That(SEntMan.HasComponent<GunUserWhitelistComponent>(gun.Value), Is.False, stage.Weapon?.Id);
            Assert.That(SEntMan.HasComponent<GunRequiresSkillsComponent>(gun.Value), Is.False, stage.Weapon?.Id);
            Assert.That(Server.System<SharedGunSystem>().GetAmmoCount(gun!.Value), Is.Positive, stage.Weapon?.Id);
            Assert.That(inventory.TryGetSlotEntity(body, "pocket1", out var pouch), Is.True);
            var spares = SComp<StorageComponent>(pouch!.Value).Container.ContainedEntities;
            Assert.That(spares, Has.Count.EqualTo(2), stage.Weapon?.Id);
            foreach (var spare in spares)
                Assert.That(SComp<MetaDataComponent>(spare).EntityPrototype!.ID, Is.EqualTo(stage.Magazine?.Id), stage.Weapon?.Id);
            var slots = Server.System<ItemSlotsSystem>();
            if (SEntMan.HasComponent<ItemSlotsComponent>(gun.Value)
                && slots.TryGetSlot(gun.Value, "gun_magazine", out var magazineSlot))
                Assert.That(slots.CanInsert(gun.Value, magazineSlot, spares[0], body, swap: true), Is.True, stage.Weapon?.Id);
        }
    }
}
