using System.Linq;
using Content.Client.Access.UI;
using Content.Client.Doors.Electronics;
using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared._RMC14.Weapons.Ranged.IFF;
using Content.Shared.DoAfter;
using Content.Shared.Inventory;
using Content.Shared.Storage.EntitySystems;
using Robust.Client.UserInterface;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.Prototypes;
using Content.Shared._RMC14.Vehicle;
using Content.Shared._RMC14.Synth;
using Content.Shared.CMU14.Threats.Mobs.SubvertedSynth;
using Content.Shared.Item.ItemToggle;
using Content.Shared.Medical;
using Content.Server._RMC14.Vehicle.Viewport;
using Content.Shared.Buckle;
using System.Numerics;
using Content.Shared._RMC14.Targeting;
using Content.Shared.Verbs;
using Content.Server._RMC14.Dropship;
using Content.Client.UserInterface.Systems.Chat;
using Content.Shared.Shuttles.Components;
using Content.Shared.Shuttles.Systems;
using Content.IntegrationTests.Fixtures;
using Content.Server._RMC14.Chat.Chat;
using Content.Shared._RMC14.Xenonids.CriticalGrace;
using Content.Shared.CMU14.Weapons.Ranged;
using Content.Shared.CMU14.Weapons.Safety;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Systems;
using Content.Shared.Random.Helpers;
using Content.Shared.StepTrigger.Systems;
using Content.Shared.Weapons.Ranged.Components;
using Content.Shared.Weapons.Ranged.Systems;
using Robust.Shared.GameObjects;
using Robust.Shared.Timing;

namespace Content.IntegrationTests.CMU14;

public sealed class CMUFieldOperationsTest : GameTest
{
    [Test]
    public async Task ResetKeysCanSubvertAndRestoreALivingSynth()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var synth = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            SEntMan.EnsureComponent<SynthComponent>(synth);
            var minds = Server.System<Content.Server.Mind.MindSystem>();
            var mind = minds.CreateMind(null);
            minds.TransferTo(mind, synth, mind: mind.Comp);
            var user = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            var defib = Server.System<SharedDefibrillatorSystem>();
            var state = Server.System<MobStateSystem>();
            var damage = Server.System<DamageableSystem>();
            var initialDamage = damage.GetTotalDamage(synth);

            void UseKey(string prototype, bool subverted)
            {
                var key = SSpawnAtPosition(prototype, map.GridCoords);
                Assert.That(Server.System<ItemToggleSystem>().TryActivate((key, null), user), Is.True);
                Assert.That(defib.CanZap((key, null), synth, user), Is.True);
                defib.Zap((key, null), synth, user);
                Assert.That(SEntMan.HasComponent<SubvertedSynthComponent>(synth), Is.EqualTo(subverted));
                Assert.That(state.IsAlive(synth), Is.True);
                Assert.That(damage.GetTotalDamage(synth), Is.EqualTo(initialDamage));
            }

            UseKey("CMUCLFSynthSubversionKey", true);
            UseKey("RMCSynthResetKeySMART", false);
        });
    }

    [Test]
    public async Task SeatedRiderCanRaiseAndLowerHatch()
    {
        var map = await Pair.CreateTestMap();
        EntityUid rider = default;
        EntityUid tank = default;
        EntityUid head = default;
        await Server.WaitAssertion(() =>
        {
            tank = SSpawnAtPosition("VehicleTank", map.GridCoords);
            Assert.That(Server.System<VehicleSystem>().TryGetInteriorEntryCoordinates(tank, 0, out var cabin), Is.True);
            var seat = SSpawnAtPosition("VehicleInteriorArmorChair", cabin);
            rider = SSpawnAtPosition("CMMobHuman", cabin);
            Assert.That(Server.System<SharedBuckleSystem>().TryBuckle(rider, rider, seat), Is.True);
            var verbs = Server.System<SharedVerbSystem>();
            var pop = verbs.GetLocalVerbs(seat, rider, typeof(Verb)).Single(v => v.Text == Loc.GetString("cmu-hatch-up"));
            verbs.ExecuteVerb(pop, rider, seat);
            head = SComp<CMUExposedRiderComponent>(rider).Head;
        });
        await Pair.RunTicksSync(5);
        await Server.WaitAssertion(() =>
        {
            Assert.That(SComp<CMUExposedRiderComponent>(rider).Vehicle, Is.EqualTo(tank));
            Assert.That(SEntMan.EntityExists(head), Is.True);
            var verbs = Server.System<SharedVerbSystem>();
            var down = verbs.GetLocalVerbs(rider, rider, typeof(Verb)).Single(v => v.Text == Loc.GetString("cmu-hatch-down"));
            verbs.ExecuteVerb(down, rider, rider);
            Assert.That(SEntMan.HasComponent<CMUExposedRiderComponent>(rider), Is.False);
        });
        await Pair.RunTicksSync(2);
        await Server.WaitAssertion(() =>
        {
            Assert.That(SEntMan.EntityExists(head), Is.False);
            SEntMan.DeleteEntity(tank);
        });
    }

    [Test]
    public void FumbleChanceRespectsSpeedAndStreak()
    {
        for (var n = 0; n < 6; n++)
        {
            var peak = 0.2f * Math.Min(n + 1, 4);
            Assert.That(CMUMouFumbleSystem.Chance(TimeSpan.FromSeconds(1.7), n), Is.EqualTo(peak).Within(0.001));
            Assert.That(CMUMouFumbleSystem.Chance(TimeSpan.FromSeconds(1.85), n), Is.EqualTo(peak / 2).Within(0.001));
            Assert.That(CMUMouFumbleSystem.Chance(TimeSpan.FromSeconds(2), n), Is.Zero);
        }
    }

    [Test]
    public async Task FumbleDropsTheLoadedMouBeforeFiring()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var timing = Server.ResolveDependency<IGameTiming>();
            var shooter = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            var hands = Server.System<SharedHandsSystem>();
            var guns = Server.System<SharedGunSystem>();
            for (var n = 0; n < 32; n++)
            {
                var gun = SSpawnAtPosition("WeaponShotgunMOU53", map.GridCoords);
                if (!SharedRandomExtensions.PredictedProb(timing, 0.8f, SEntMan.GetNetEntity(gun), SEntMan.GetNetEntity(shooter)))
                    continue;
                Assert.That(hands.TryPickupAnyHand(shooter, gun), Is.True);
                Server.System<CMUGunSafetySystem>().SetSafety(gun, false, playSound: false);
                var state = SComp<CMUMouFumbleComponent>(gun);
                state.LastShooter = shooter;
                state.LastShot = timing.CurTime - TimeSpan.FromSeconds(1.7);
                state.RushedCycles = 3;
                state.Reloaded = true;
                Assert.That(guns.GetAmmoCount(gun), Is.EqualTo(3));
                var shots = guns.AttemptShoot((gun, SComp<GunComponent>(gun)), shooter, map.GridCoords.Offset(new Vector2(5, 0)));
                Assert.That(shots, Is.Null.Or.Empty);
                Assert.That(hands.IsHolding(shooter, gun), Is.False);
                Assert.That(guns.GetAmmoCount(gun), Is.Zero);
                Assert.That(state.RushedCycles, Is.Zero);
                return;
            }
            Assert.Fail("Failed to select a deterministic fumble roll.");
        });
    }

    [TestCase("CMMobHuman")]
    [TestCase("CMXenoDrone")]
    public async Task CriticalAndLethalHitsTakeEffectImmediately(string prototype)
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var mob = SSpawnAtPosition(prototype, map.GridCoords);
            var lethal = SSpawnAtPosition(prototype, map.GridCoords);
            var threshold = Server.System<MobThresholdSystem>();
            var damage = Server.System<DamageableSystem>();
            var state = Server.System<MobStateSystem>();
            Assert.That(threshold.TryGetThresholdForState(mob, MobState.Critical, out var crit), Is.True);
            Assert.That(threshold.TryGetThresholdForState(lethal, MobState.Dead, out var dead), Is.True);
            var hit = new DamageSpecifier();
            hit.DamageDict["Blunt"] = crit!.Value + 5;
            damage.TryChangeDamage(mob, hit, ignoreResistances: true);
            Assert.That(state.IsCritical(mob), Is.True);
            Assert.That(SEntMan.HasComponent<InCriticalGraceComponent>(mob), Is.False);
            hit.DamageDict["Blunt"] = dead!.Value + 5;
            damage.TryChangeDamage(lethal, hit, ignoreResistances: true);
            Assert.That(state.IsDead(lethal), Is.True);
        });
    }

    [Test]
    public async Task XenoSpeechReplacesLocalizedTermsAndPreservesOtherWords()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var xeno = SSpawnAtPosition("CMXenoDrone", map.GridCoords);
            var chat = Server.System<CMChatSystem>();
            const string ordinary = "landing zone";
            Assert.That(chat.SanitizeMessageReplaceWords(xeno, ordinary), Is.EqualTo(ordinary));

            var message = $"{Loc.GetString("cm-chatsan-word-bro").ToUpperInvariant()}, {ordinary}, " +
                          $"{Loc.GetString("cm-chatsan-word-lz").ToUpperInvariant()}, " +
                          $"{Loc.GetString("cm-chatsan-word-sniper")} and {Loc.GetString("cm-chatsan-word-marines")}";
            var expected = $"{Loc.GetString("cm-chatsan-replacement-bro").ToUpperInvariant()}, {ordinary}, " +
                           $"{Loc.GetString("cm-chatsan-replacement-lz").ToUpperInvariant()}, " +
                           $"{Loc.GetString("cm-chatsan-replacement-sniper")} and {Loc.GetString("cm-chatsan-replacement-marines")}";

            Assert.That(chat.SanitizeMessageReplaceWords(xeno, message), Is.EqualTo(expected));
        });
    }

    [Test]
    public async Task GunpointWarnsUntilGunIsDropped()
    {
        var map = await Pair.CreateTestMap();
        EntityUid shooter = default;
        EntityUid target = default;
        EntityUid gun = default;
        await Server.WaitAssertion(() =>
        {
            shooter = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            target = SSpawnAtPosition("CMMobHuman", map.GridCoords.Offset(new Vector2(3, 0)));
            gun = SSpawnAtPosition("WeaponShotgunMOU53", map.GridCoords);
            Assert.That(Server.System<SharedHandsSystem>().TryPickupAnyHand(shooter, gun), Is.True);
            var verbs = Server.System<SharedVerbSystem>();
            var aim = verbs.GetLocalVerbs(target, shooter, typeof(Verb))
                .Single(verb => verb.Text == Loc.GetString("cmu-aim-at"));
            verbs.ExecuteVerb(aim, shooter, target);
        });
        await Pair.RunTicksSync(5);
        await Server.WaitAssertion(() =>
        {
            Assert.That(SEntMan.HasComponent<RMCTargetedComponent>(target), Is.True);
            Assert.That(Server.System<DamageableSystem>().GetTotalDamage(target).Float(), Is.Zero);
            Assert.That(Server.System<SharedHandsSystem>().TryDrop(shooter, gun), Is.True);
        });
        await Pair.RunTicksSync(3);
        await Server.WaitAssertion(() => Assert.That(SEntMan.HasComponent<RMCTargetedComponent>(target), Is.False));
    }

    [Test]
    public void SilentHijackWarnsAtTwoMinutes()
    {
        var flight = new FTLComponent { State = FTLState.Travelling, StateTime = new(default, TimeSpan.FromSeconds(170)) };
        Assert.That(DropshipSystem.SilentWarningDue(flight, TimeSpan.FromSeconds(59), 10), Is.False);
        Assert.That(DropshipSystem.SilentWarningDue(flight, TimeSpan.FromSeconds(60), 10), Is.True);
        flight.State = FTLState.Starting;
        flight.TravelTime = 5;
        flight.StateTime = new(default, TimeSpan.FromSeconds(5));
        Assert.That(DropshipSystem.SilentWarningDue(flight, default, 10), Is.True);
        flight.State = FTLState.Cooldown;
        Assert.That(DropshipSystem.SilentWarningDue(flight, TimeSpan.FromSeconds(300), 10), Is.False);
    }

    [Test]
    public async Task TattooReplacesGOVFORProtectionIncludingId()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var recruit = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            var artist = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            var card = SSpawnAtPosition("AU14IDCardGOVFORPlatCo", map.GridCoords);
            Assert.That(Server.System<InventorySystem>().TryEquip(recruit, card, "id", force: true), Is.True);
            var iff = Server.System<GunIFFSystem>();
            iff.SetUserFaction(recruit, "GOVFOR");
            var gun = SSpawnAtPosition("AU14TattooGun", map.GridCoords);
            var ink = SSpawnAtPosition("AU14TattooInkCartridge", map.GridCoords);
            Assert.That(Server.System<SharedStorageSystem>().Insert(gun, ink, out _), Is.True);
            Assert.That(iff.IsInFaction(recruit, "GOVFOR"), Is.True);
            var finished = new TattooDoAfterEvent();
            var args = new DoAfterArgs(SEntMan, artist, TimeSpan.FromSeconds(10), finished, gun, recruit, gun);
            finished.DoAfter = new DoAfter(0, args, TimeSpan.Zero);
            SEntMan.EventBus.RaiseLocalEvent(gun, finished);
            Assert.That(iff.IsInFaction(recruit, "GOVFOR"), Is.False);
            Assert.That(iff.IsInFaction(recruit, "FactionCLF"), Is.True);
            Assert.That(SEntMan.HasComponent<ItemIFFComponent>(card), Is.True);
        });
    }

    [Test]
    public async Task DoorAccessSearchFindsInheritedJobGroups()
    {
        await Client.WaitAssertion(() =>
        {
            using var menu = new DoorElectronicsConfigurationMenu();
            menu.Reset(Client.ResolveDependency<IPrototypeManager>(), ["CMAccessColonyBrig", "CMAccessColonyArmory"]);
            var search = menu.FindControl<LineEdit>("AccessSearch");
            var levels = menu.FindControl<Control>("AccessLevelControlContainer").Children.OfType<AccessLevelControl>().Single();
            var brig = levels.ButtonsList["CMAccessColonyBrig"];
            brig.Pressed = true;
            search.SetText("unmatched", invokeEvent: true);
            Assert.That(brig.Visible, Is.False);
            search.SetText("cmb warden", invokeEvent: true);
            Assert.That(brig.Visible, Is.True);
            Assert.That(brig.Pressed, Is.True);
        });
    }

    [Test]
    public void RadioBindingsOverrideLettersNumbersAndPunctuation()
    {
        var keys = CMURadioKeys.Read("Medical,,Command");
        Assert.That(keys['1'], Is.EqualTo("Medical"));
        Assert.That(keys['3'], Is.EqualTo("Command"));
        keys['h'] = "Medical";
        keys[','] = "Command";
        keys['='] = "Medical";
        Assert.That(CMURadioKeys.Read(CMURadioKeys.Write(keys)), Is.EquivalentTo(keys));
    }

    [Test]
    public async Task HumveeDoesNotOfferHatches()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var humvee = SSpawnAtPosition("VehicleHumvee", map.GridCoords);
            Assert.That(Server.System<VehicleSystem>().TryGetInteriorEntryCoordinates(humvee, 0, out var cabin), Is.True);
            var seat = SSpawnAtPosition("VehicleInteriorArmorChair", cabin);
            var rider = SSpawnAtPosition("CMMobHuman", cabin);
            Assert.That(Server.System<SharedBuckleSystem>().TryBuckle(rider, rider, seat), Is.True);
            var verbs = Server.System<SharedVerbSystem>();
            foreach (var target in new[] { seat, rider })
                Assert.That(verbs.GetLocalVerbs(target, rider, typeof(Verb)).Any(v => v.Text == Loc.GetString("cmu-hatch-up")), Is.False);
            SEntMan.DeleteEntity(humvee);
        });
    }

    [Test]
    public async Task MineRequiresVehicleOrHigherCaste()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var mine = SSpawnAtPosition("CMUExplosiveAntitankMineM19", map.GridCoords);
            SComp<Content.Shared._RMC14.Explosion.RMCLandmineComponent>(mine).Armed = true;
            foreach (var (proto, triggers) in new[] { ("CMMobHuman", false), ("CMXenoDrone", false), ("CMXenoWarrior", true) })
            {
                var tripper = SSpawnAtPosition(proto, map.GridCoords);
                var ev = new StepTriggerAttemptEvent { Source = mine, Tripper = tripper };
                SEntMan.EventBus.RaiseLocalEvent(mine, ref ev);
                Assert.That(ev.Cancelled, Is.EqualTo(!triggers), proto);
            }
        });
    }
}
