using Content.IntegrationTests.Fixtures;
using Content.Server.Station.Systems;
using Content.Shared._RMC14.Weapons.Ranged.IFF;
using Content.Shared.Inventory;
using Content.Shared.Preferences;
using Content.Shared.Preferences.Loadouts;

namespace Content.IntegrationTests.RuMC.Roles;

[TestFixture]
public sealed class RuMCIdIffTest : GameTest
{
    private const string Doctor = "AU14JobGOVFORMilitaryDoctor";
    private const string Nurse = "AU14JobGOVFORNurse";
    private const string Synth = "AU14JobGOVFORAuxSupportSynth";

    [TestCase("AU14JobOPFORMilitaryDoctor", Doctor, "GOVFORDoctorEquipmentAU14", "GOVFORDoctorSpecializationSurgeonAU14", "AU14IDCardGOVFORDoctorSurgeon", "OPFOR", "GOVFOR")]
    [TestCase("AU14JobOPFORNurse", Nurse, "GOVFORNurseEquipmentAU14", "GOVFORNurseSpecializationSurgicalAU14", "AU14IDCardGOVFORNurseSurgical", "OPFOR", "GOVFOR")]
    [TestCase("AU14JobOPFORAuxSupportSynth", Synth, "GOVFORSynthSpecializationAU14", "GOVFORSynthSpecializationMedicalAU14", "AU14IDCardGOVFORAuxSupportSynthMedical", "OPFOR", "GOVFOR")]
    [TestCase(Doctor, Doctor, "GOVFORDoctorEquipmentAU14", "GOVFORDoctorSpecializationSurgeonAU14", "AU14IDCardGOVFORDoctorSurgeon", "GOVFOR", "OPFOR")]
    public async Task SpecializationCardMatchesSide(string job, string loadoutJob, string group, string specialization, string card, string own, string enemy)
    {
        var key = $"Job{loadoutJob}";
        var loadout = new RoleLoadout(key);
        loadout.SelectedLoadouts[group] = [new Loadout { Prototype = specialization }];
        var profile = new HumanoidCharacterProfile().WithLoadout(key, loadout);

        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var mob = Server.System<StationSpawningSystem>().SpawnPlayerMob(map.GridCoords, job, profile, station: null);
            Assert.That(Server.System<InventorySystem>().TryGetSlotEntity(mob, "id", out var id), Is.True);

            var iff = Server.System<GunIFFSystem>();
            Assert.Multiple(() =>
            {
                Assert.That(SEntMan.GetComponent<MetaDataComponent>(id!.Value).EntityPrototype?.ID, Is.EqualTo(card));
                Assert.That(iff.HasFaction(id.Value, own), Is.True, "card has its own side's IFF");
                Assert.That(iff.HasFaction(id.Value, enemy), Is.False, "card has the enemy IFF");
                Assert.That(iff.IsInFaction(mob, enemy), Is.False, "enemy weapons treat the wearer as friendly");
            });
        });
    }
}
