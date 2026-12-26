using System.Linq;
using System.Reflection;
using Content.IntegrationTests.Fixtures;
using Content.Server._RMC14.Vehicle;
using Content.Server.Chat.Managers;
using Content.Server.CMU14.Round;
using Content.Server.GameTicking;
using Content.Server.GameTicking.Presets;
using Content.Shared._RMC14.Intel;
using Content.Shared._RMC14.Intel.Tech;
using Content.Shared._RMC14.Vehicle;
using Content.Shared._RMC14.Vehicle.Supply;
using Content.Shared._RMC14.Weapons.Ranged.Overheat;
using Content.Shared.CMU14.util;
using Content.Shared.Containers.ItemSlots;
using Content.Shared.Weapons.Ranged.Systems;
using Moq;
using Robust.Shared.Localization;
using Robust.Shared.Prototypes;

namespace Content.IntegrationTests.CMU14.Vehicle;

public sealed class CMUGovforVehicleTest : GameTest
{
    private static readonly ProtoId<PlatoonPrototype> USCM = "USCM";
    private static readonly ProtoId<GamePresetPrototype> DistressSignal = "DistressSignal"; // RuMC edit
    private static readonly ProtoId<GamePresetPrototype> Insurgency = "Insurgency"; // RuMC edit

    // Recycling a map retains the selected preset, platoons and tech tree overrides.
    public override PoolSettings PoolSettings => new() { Destructive = true };

    [TestCase("DistressSignal", 80, 100, "cmu-tech-govfor")]
    [TestCase("Insurgency", 100, 120, "cmu-tech-insurgency")]
    public async Task PopulationAndPurchasesControlTheLift(string mode, int apcAt, int tankAt, string prefix)
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var round = Server.System<AuRoundSystem>();
            round.SetPreset(SProtoMan.Index<GamePresetPrototype>(mode));
            var platoons = Server.System<PlatoonSpawnRuleSystem>();
            platoons.SelectedGovforPlatoon = SProtoMan.Index(USCM);
            var console = SSpawnAtPosition("VehicleSupplyConsole", map.GridCoords);
            var depot = SComp<VehicleSupplyConsoleComponent>(console);
            depot.Faction = Team.GovFor;
            var supply = Server.System<VehicleSupplySystem>();
            var research = SSpawnAtPosition("RMCTechTreeConsoleGovfor", map.GridCoords);
            var actor = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            var tree = Server.System<IntelSystem>().EnsureTechTree(Team.GovFor).Comp.Tree;
            var apc = prefix + "-apc";
            var tank = prefix + "-tank";

            bool Available(string group) => supply.GetCatalog(console, depot).Any(v => v.Group == group);

            foreach (var count in new[] { tankAt, tankAt - 1, apcAt, apcAt - 1 })
            {
                round.ResetLockedDistressSignalThirdParties();
                round.LockVehiclePopulation(count);
                round.LockVehiclePopulation(200);
                supply.ReapplySupplyCatalogs();
                Assert.That(Available("vehicle-apc"), Is.EqualTo(count >= apcAt));
                Assert.That(Available("vehicle-tank"), Is.EqualTo(count >= tankAt));
                Assert.That(Available("vehicle-armed"), Is.True);
                Assert.That(Available("vehicle-fighter"), Is.EqualTo(mode != "Insurgency"));
                Assert.That(tree.Options[1].Count(o => o.Name == apc), Is.EqualTo(count < apcAt ? 1 : 0));
                Assert.That(tree.Options[2].Count(o => o.Name == tank), Is.EqualTo(count < tankAt ? 1 : 0));
                Assert.That(supply.TryGetGovforVehicleAnnouncement(out var message), Is.True);
                var expected = count < apcAt ? Loc.GetString("cmu-govfor-low-pop-armor")
                    : count < tankAt ? Loc.GetString("cmu-govfor-low-pop-tank") : null;
                Assert.That(message, Is.EqualTo(expected));
            }

            void Buy(int tier, string option, int cost)
            {
                var index = tree.Options[tier].FindIndex(o => o.Name == option);
                Assert.That(tree.Options[tier][index].CurrentCost, Is.EqualTo(cost));
                tree.Tier = tier;
                tree.Points = cost;
                SEntMan.EventBus.RaiseLocalEvent(research, new TechPurchaseOptionBuiMsg(tier, index)
                {
                    Actor = actor, Team = Team.GovFor, UiKey = TechControlConsoleUI.Key,
                });
                Assert.That(tree.Points.Double(), Is.Zero);
            }

            Buy(1, apc, 15);
            Assert.That(Available("vehicle-apc"), Is.True);
            Assert.That(Available("vehicle-tank"), Is.False);
            Buy(2, tank, 25);
            Assert.That(Available("vehicle-tank"), Is.True);
            Assert.That(Available("vehicle-apc"), Is.True);
        });
    }

    [Test]
    public async Task LobbyWaitsForPlatoonAndAnnouncesOnlyOnce()
    {
        await Server.WaitAssertion(() =>
        {
            var round = Server.System<AuRoundSystem>();
            round.SetPreset(SProtoMan.Index<GamePresetPrototype>("Insurgency"));
            round.ResetLockedDistressSignalThirdParties();
            var platoons = Server.System<PlatoonSpawnRuleSystem>();
            platoons.SelectedGovforPlatoon = null;
            var ticker = Server.System<GameTicker>();
            const BindingFlags flags = BindingFlags.Instance | BindingFlags.NonPublic;
            var check = typeof(GameTicker).GetMethod("TryLockAndAnnounceDistressSignalSurvivors", flags)!;
            var field = typeof(GameTicker).GetField("_chatManager", flags)!;
            var original = field.GetValue(ticker);
            var chat = new Mock<IChatManager>();
            try
            {
                field.SetValue(ticker, chat.Object);
                check.Invoke(ticker, [false]);
                Assert.That(round.VehiclePopulation, Is.Not.Null);
                Assert.That(chat.Invocations, Is.Empty);
                platoons.SelectedGovforPlatoon = SProtoMan.Index(USCM);
                check.Invoke(ticker, [false]);
                check.Invoke(ticker, [true]);
                var expected = Loc.GetString("cmu-govfor-low-pop-armor");
                chat.Verify(c => c.DispatchServerAnnouncement(expected, null), Times.Once);
                chat.VerifyNoOtherCalls();
            }
            finally
            {
                field.SetValue(ticker, original);
            }
        });
    }

    // RuMC edit start: a queued preset must never change purchases in the current round.
    [Test]
    public async Task InsurgencyRemovesOnlyGovforReinforcementsAcrossAllTiers()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var intel = Server.System<IntelSystem>();
            var round = Server.System<AuRoundSystem>();
            round.SetPreset(SProtoMan.Index(DistressSignal));
            var console = SSpawnAtPosition("RMCTechTreeConsoleGovfor", map.GridCoords);
            var display = SComp<TechControlConsoleComponent>(console);
            var early = intel.EnsureTechTree(Team.GovFor);
            intel.UpdateTree(early);
            const string relief = "cmu-tech-govfor-icrc-relief";
            Assert.That(Names(display.Tree), Does.Contain(relief));

            var current = typeof(GameTicker).GetProperty(nameof(GameTicker.CurrentPreset))!;
            var ticker = Server.System<GameTicker>();
            current.SetValue(ticker, SProtoMan.Index(DistressSignal));
            round.SetPreset(SProtoMan.Index(Insurgency));
            Server.System<VehicleSupplySystem>().ReapplySupplyCatalogs();
            Assert.That(Names(early.Comp.Tree), Does.Contain(relief), "Insurgency is only queued for next round.");
            Assert.That(Names(display.Tree), Does.Contain("cmu-tech-govfor-forecon"));

            current.SetValue(ticker, null);
            Server.System<VehicleSupplySystem>().ReapplySupplyCatalogs();
            Assert.That(Names(early.Comp.Tree), Does.Not.Contain(relief));
            Assert.That(Names(display.Tree), Does.Not.Contain("cmu-tech-govfor-forecon"));
            SEntMan.DeleteEntity(early.Owner);

            current.SetValue(ticker, SProtoMan.Index(Insurgency));
            round.SetPreset(SProtoMan.Index(DistressSignal));
            Assert.That(Names(intel.EnsureTechTree(Team.CLF).Comp.Tree), Does.Contain("cmu-tech-clf-reinforcements"));
            round.LockVehiclePopulation(200);
            foreach (var (id, call) in new[]
            {
                ("USCM", "cmu-tech-govfor-forecon"),
                ("UPP", "cmu-tech-upp-k9-mp"),
                ("RMC", "cmu-tech-twe-iasf-mortar"),
                ("ProdigySF", "cmu-tech-prodigy-part-yankee"),
            })
            {
                var platoon = SProtoMan.Index<PlatoonPrototype>(id);
                intel.SetTeamTechTreeOverride(Team.GovFor, platoon.TechTree);
                intel.SetTeamTechTreeOverride(Team.OpFor, platoon.TechTree);
                var gov = intel.EnsureTechTree(Team.GovFor);
                var op = intel.EnsureTechTree(Team.OpFor);
                Assert.That(Names(op.Comp.Tree), Does.Contain(call).And.Contain(relief), id);
                Assert.That(Names(gov.Comp.Tree), Does.Not.Contain(call).And.Not.Contain(relief), id);
                Assert.That(Names(gov.Comp.Tree), Does.Contain("cmu-tech-tier-four")
                    .And.Contain("cmu-tech-govfor-req-budget").And.Contain("cmu-tech-govfor-disk-smoke"), id);
                Assert.That(gov.Comp.Tree.Options.SelectMany(t => t).SelectMany(o => o.Events)
                    .OfType<TechPartySpawnEvent>(), Is.Empty, id);

                SEntMan.DeleteEntity(gov.Owner);
                SEntMan.DeleteEntity(op.Owner);
            }

            intel.SetTeamTechTreeOverride(Team.GovFor, "RMCIntelTechTree");
            intel.SetTeamTechTreeOverride(Team.OpFor, "RMCIntelTechTree");
            var govCryo = Names(intel.EnsureTechTree(Team.GovFor).Comp.Tree);
            var opCryo = Names(intel.EnsureTechTree(Team.OpFor).Comp.Tree);
            foreach (var option in new[] { "Wake Up Additional Troops", "Wake Up Additional Specialist" })
            {
                Assert.That(opCryo, Does.Contain(option));
                Assert.That(govCryo, Does.Not.Contain(option));
            }
            Assert.That(govCryo, Does.Contain("Unlock Tier 4"));
        });

        static string[] Names(IntelTechTree tree) => tree.Options.SelectMany(t => t).Select(o => o.Name).ToArray();
    }
    // RuMC edit end

    [Test]
    public async Task EachFactionLosesOnlyOnePartyInEachEarlyTier()
    {
        await Server.WaitAssertion(() =>
        {
            var intel = Server.System<IntelSystem>();
            var round = Server.System<AuRoundSystem>();
            round.LockVehiclePopulation(70);
            var platoons = Server.System<PlatoonSpawnRuleSystem>();
            foreach (var id in new[] { "USCM", "UPP", "RMC", "ProdigySF", "CMBCIU" })
            {
                var platoon = SProtoMan.Index<PlatoonPrototype>(id);
                platoons.SelectedGovforPlatoon = platoon;
                intel.SetTeamTechTreeOverride(Team.GovFor, platoon.TechTree);
                intel.SetTeamTechTreeOverride(Team.OpFor, platoon.TechTree);
                var gov = intel.EnsureTechTree(Team.GovFor);
                var op = intel.EnsureTechTree(Team.OpFor);
                for (var tier = 1; tier <= 4; tier++)
                {
                    int Parties(IntelTechTree tree) => tree.Options[tier].Count(o => o.Events.Any(e => e is TechPartySpawnEvent));
                    Assert.That(Parties(gov.Comp.Tree), Is.EqualTo(Parties(op.Comp.Tree) - (tier <= 2 ? 1 : 0)), id);
                }

                Assert.That(gov.Comp.Tree.Options[1].Any(o => o.Name == "cmu-tech-govfor-apc"),
                    Is.EqualTo(id is not ("RMC" or "ProdigySF")), id);
                Assert.That(gov.Comp.Tree.Options[2].Any(o => o.Name == "cmu-tech-govfor-tank"),
                    Is.EqualTo(id != "CMBCIU"), id);
                Assert.That(Server.System<VehicleSupplySystem>().TryGetGovforVehicleAnnouncement(out var message), Is.True);
                Assert.That(message, Is.EqualTo(id switch
                {
                    "RMC" or "ProdigySF" => Loc.GetString("cmu-govfor-low-pop-tank"),
                    "CMBCIU" => Loc.GetString("cmu-govfor-low-pop-apc"),
                    _ => Loc.GetString("cmu-govfor-low-pop-armor"),
                }), id);
                SEntMan.DeleteEntity(gov.Owner);
                SEntMan.DeleteEntity(op.Owner);
            }
        });
    }

    [Test]
    public async Task HumveeHasSlowerTraversalAndTemporaryOverheat()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var slots = Server.System<ItemSlotsSystem>();
            var vehicle = SSpawnAtPosition("VehicleHumvee", map.GridCoords);
            Assert.That(slots.TryGetSlot(vehicle, "turret", out var mount), Is.True);
            var turret = mount!.Item!.Value;
            Assert.That(SComp<VehicleTurretComponent>(turret).RotationSpeed, Is.EqualTo(90));
            Assert.That(slots.TryGetSlot(turret, "turret-cannon", out var slot), Is.True);
            var gun = slot!.Item!.Value;
            var heat = SComp<OverheatComponent>(gun);
            var system = Server.System<OverheatSystem>();
            var actor = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            bool CanShoot()
            {
                var attempt = new AttemptShootEvent(actor, null, map.GridCoords, null);
                SEntMan.EventBus.RaiseLocalEvent(gun, ref attempt);
                return !attempt.Cancelled;
            }

            Assert.That(CanShoot(), Is.True);
            for (var shot = 0; shot < 30; shot++)
            {
                Assert.That(heat.OverHeated, Is.False);
                var fired = new GunShotEvent(actor, [], map.GridCoords, map.GridCoords);
                SEntMan.EventBus.RaiseLocalEvent(gun, ref fired);
                system.Update(0.2f);
            }
            Assert.That(heat.OverHeated, Is.True);
            Assert.That(heat.EmergencyCooldownDelay, Is.EqualTo(TimeSpan.FromSeconds(5)));
            heat.OverHeatedAt = SGameTiming.CurTime - TimeSpan.FromSeconds(4.9);
            system.Update(0f);
            Assert.That(heat.OverHeated, Is.True);
            Assert.That(CanShoot(), Is.False);
            heat.OverHeatedAt -= TimeSpan.FromSeconds(0.2);
            system.Update(0f);
            Assert.That(heat.OverHeated, Is.False);
            Assert.That(heat.Heat, Is.Zero);
            Assert.That(CanShoot(), Is.True);
            foreach (var variant in new[] { "VehicleSPPVanCannon", "VehicleHumveeARCCannon" })
                Assert.That(SEntMan.HasComponent<OverheatComponent>(SSpawnAtPosition(variant, map.GridCoords)), Is.False);
        });
    }
}
