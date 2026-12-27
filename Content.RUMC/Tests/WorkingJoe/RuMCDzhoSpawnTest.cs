using Content.IntegrationTests.Fixtures;
using Content.Server._RuMC14.WorkingJoe;
using Content.Server.CMU14.Round;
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

    [TestCase("UPP", "WEYU", true, "RuMCMobDzhoAutomaton")]
    [TestCase("BEAR", "USCM", true, "RuMCMobDzhoAutomaton")]
    [TestCase("USCM", "UPP", false, "RuMCMobDzhoAutomatonOPFOR")]
    [TestCase("WEYU", "BEAR", false, "RuMCMobDzhoAutomatonOPFOR")]
    [TestCase("USCM", "BEAR", true, "AU14MobWorkingJoeGOVFOR")]
    [TestCase("UPP", "WEYU", false, "AU14MobWorkingJoeOPFOR")]
    public async Task JoeMatchesOwnPlatoon(string govfor, string opfor, bool isGovfor, string expected)
    {
        var map = await Pair.CreateTestMap();
        EntityUid joe = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var rules = Server.System<PlatoonSpawnRuleSystem>();
                var previousGovfor = rules.SelectedGovforPlatoon;
                var previousOpfor = rules.SelectedOpforPlatoon;
                try
                {
                    rules.SelectedGovforPlatoon = SProtoMan.Index<PlatoonPrototype>(govfor);
                    rules.SelectedOpforPlatoon = SProtoMan.Index<PlatoonPrototype>(opfor);
                    var job = isGovfor ? "AU14JobGOVFORWorkingJoe" : "AU14JobOPFORWorkingJoe";
                    var slots = new Dictionary<ProtoId<JobPrototype>, int> { [job] = 2 };
                    RuMCDzhoAssignment.ApplySlots(slots, isGovfor ? "govfor" : "opfor", isGovfor ? govfor : opfor);
                    Assert.That(slots[job], Is.EqualTo(expected.StartsWith("RuMC", StringComparison.Ordinal) ? 3 : 2));
                    joe = Server.System<StationSpawningSystem>().SpawnPlayerMob(map.GridCoords, job, null, null);
                    Assert.That(SEntMan.GetComponent<MetaDataComponent>(joe).EntityPrototype?.ID, Is.EqualTo(expected));
                    if (!expected.StartsWith("RuMCMobDzhoAutomaton", StringComparison.Ordinal))
                        return;

                    var inventory = Server.System<InventorySystem>();
                    Assert.That(inventory.TryGetSlotEntity(joe, "ears", out var headset), Is.True);
                    Assert.That(SEntMan.GetComponent<MetaDataComponent>(headset!.Value).EntityPrototype?.ID,
                        Is.EqualTo(isGovfor ? "AU14HeadsetGovforMarineMP" : "AU14HeadsetOpforMarineMP"));
                    foreach (var slot in new[] { "shoes", "gloves", "jumpsuit", "belt" })
                        Assert.That(inventory.TryGetSlotEntity(joe, slot, out _), Is.True, slot);
                }
                finally
                {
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
