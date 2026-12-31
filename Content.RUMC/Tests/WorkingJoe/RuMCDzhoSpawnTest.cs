using Content.IntegrationTests.Fixtures;
using Content.Server._RuMC14.WorkingJoe;
using Content.Server.CMU14.Round;
using Content.Server.GameTicking;
using Content.Server.GameTicking.Presets;
using Content.Shared.CMU14.Threats.Mobs.WorkingJoe;
using Content.Shared.Roles;
using Robust.Shared.Prototypes;
using Content.Server.Station.Systems;
using Content.Shared.CMU14.util;
using Content.Shared.Inventory;

namespace Content.IntegrationTests._RuMC14.WorkingJoe;

[TestFixture]
public sealed class RuMCDzhoSpawnTest : GameTest
{
    [TestCase("RuMCMobDzhoAutomaton", "gloves", "RMCHandsVeteran")]
    [TestCase("RuMCMobDzhoAutomatonOPFOR", "shoes", "CMBootsBlackFilled")]
    public async Task JoeCanReequipIssuedGearButNotOtherArmor(string body, string slot, string otherArmor)
    {
        var map = await Pair.CreateTestMap();
        EntityUid joe = default;
        EntityUid other = default;
        EntityUid? issued = null;
        try
        {
            await Server.WaitAssertion(() =>
            {
                joe = SEntMan.SpawnAtPosition(body, map.GridCoords);
                other = SEntMan.SpawnAtPosition(otherArmor, map.GridCoords);
                var inventory = Server.System<InventorySystem>();
                Assert.That(inventory.TryUnequip(joe, slot, out issued, silent: true), Is.True);
                Assert.That(inventory.TryEquip(joe, other, slot, silent: true), Is.False);
                Assert.That(inventory.TryEquip(joe, issued!.Value, slot, silent: true), Is.True);
            });
        }
        finally
        {
            if (joe != default)
                await Pair.DeleteEntityTreeLeafFirst(joe);
            if (issued is { } item && SEntMan.EntityExists(item))
                await Pair.DeleteEntityTreeLeafFirst(item);
            if (other != default && SEntMan.EntityExists(other))
                await Pair.DeleteEntityTreeLeafFirst(other);
        }
    }

    [Test]
    public void PlatoonDoesNotReopenDisabledOrMissingJobs()
    {
        var slots = new Dictionary<ProtoId<JobPrototype>, int> { ["AU14JobGOVFORWorkingJoe"] = 0 };
        RuMCDzhoAssignment.ApplySlots(slots, "ForceOnForce", "govfor", "UPP");
        RuMCDzhoAssignment.ApplySlots(slots, "ForceOnForce", "opfor", "BEAR");
        Assert.That(slots["AU14JobGOVFORWorkingJoe"], Is.Zero);
        Assert.That(slots.ContainsKey("AU14JobOPFORWorkingJoe"), Is.False);
    }

    [TestCase("ForceOnForce", "UPP", "WEYU", true, "RuMCMobDzhoAutomaton")]
    [TestCase("ForceOnForce", "BEAR", "USCM", true, "RuMCMobDzhoAutomaton")]
    [TestCase("ForceOnForce", "USCM", "UPP", false, "RuMCMobDzhoAutomatonOPFOR")]
    [TestCase("ForceOnForce", "WEYU", "BEAR", false, "RuMCMobDzhoAutomatonOPFOR")]
    [TestCase("ForceOnForce", "USCM", "BEAR", true, "AU14MobWorkingJoeGOVFOR")]
    [TestCase("ForceOnForce", "UPP", "WEYU", false, "AU14MobWorkingJoeOPFOR")]
    [TestCase("DistressSignal", "UPP", "USCM", true, "AU14MobWorkingJoeGOVFOR")]
    [TestCase("Insurgency", "BEAR", "WEYU", true, "AU14MobWorkingJoeGOVFOR")]
    public async Task JoeMatchesOwnPlatoon(string mode, string govfor, string opfor, bool isGovfor, string expected)
    {
        var map = await Pair.CreateTestMap();
        EntityUid joe = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var ticker = Server.System<GameTicker>();
                var previousMode = ticker.CurrentPreset;
                var preset = typeof(GameTicker).GetProperty(nameof(GameTicker.CurrentPreset))!;
                var rules = Server.System<PlatoonSpawnRuleSystem>();
                var previousGovfor = rules.SelectedGovforPlatoon;
                var previousOpfor = rules.SelectedOpforPlatoon;
                try
                {
                    preset.SetValue(ticker, SProtoMan.Index<GamePresetPrototype>(mode));
                    rules.SelectedGovforPlatoon = SProtoMan.Index<PlatoonPrototype>(govfor);
                    rules.SelectedOpforPlatoon = SProtoMan.Index<PlatoonPrototype>(opfor);
                    var job = isGovfor ? "AU14JobGOVFORWorkingJoe" : "AU14JobOPFORWorkingJoe";
                    var slots = new Dictionary<ProtoId<JobPrototype>, int> { [job] = 2 };
                    RuMCDzhoAssignment.ApplySlots(slots, mode, isGovfor ? "govfor" : "opfor", isGovfor ? govfor : opfor);
                    Assert.That(slots[job], Is.EqualTo(expected.StartsWith("RuMC", StringComparison.Ordinal) ? 3 : 2));
                    joe = Server.System<StationSpawningSystem>().SpawnPlayerMob(map.GridCoords, job, null, null);
                    Assert.That(SEntMan.GetComponent<MetaDataComponent>(joe).EntityPrototype?.ID, Is.EqualTo(expected));
                    if (!expected.StartsWith("RuMCMobDzhoAutomaton", StringComparison.Ordinal))
                        return;

                    var voice = SEntMan.GetComponent<WorkingJoeVoiceComponent>(joe);
                    Assert.That(voice.VoiceTag, Is.EqualTo("WorkingJoe"));
                    Assert.That(voice.DeathSounds, Does.Contain("CMUWorkingJoeRussianDeath"));
                    var inventory = Server.System<InventorySystem>();
                    Assert.That(inventory.TryGetSlotEntity(joe, "ears", out var headset), Is.True);
                    Assert.That(SEntMan.GetComponent<MetaDataComponent>(headset!.Value).EntityPrototype?.ID,
                        Is.EqualTo(isGovfor ? "AU14HeadsetGovforMarineMP" : "AU14HeadsetOpforMarineMP"));
                    foreach (var slot in new[] { "shoes", "gloves", "jumpsuit", "belt" })
                        Assert.That(inventory.TryGetSlotEntity(joe, slot, out _), Is.True, slot);
                }
                finally
                {
                    preset.SetValue(ticker, previousMode);
                    rules.SelectedGovforPlatoon = previousGovfor;
                    rules.SelectedOpforPlatoon = previousOpfor;
                }
            });
        }
        finally
        {
            if (joe != default)
                await Pair.DeleteEntityTreeLeafFirst(joe);
        }
    }
}
