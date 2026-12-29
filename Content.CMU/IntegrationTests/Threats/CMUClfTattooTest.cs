using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Weapons.Ranged.IFF;
using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared.DoAfter;
using Content.Shared.Interaction;
using Content.Shared.Mind;
using Content.Shared.Roles;
using Content.Shared.Roles.Components;
using Content.Shared.Storage;
using Content.Shared.Storage.EntitySystems;

namespace Content.IntegrationTests.CMU14.Threats;

[TestFixture]
public sealed class CMUClfTattooTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task ProtectedJobsRejectOffersAndLateCompletionWithoutSpendingInk()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var artist = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            SEntMan.EnsureComponent<CLFMemberComponent>(artist);
            var recruit = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            var minds = Server.System<SharedMindSystem>();
            var mind = minds.GetOrCreateMind(ServerSession!.UserId);
            minds.TransferTo(mind, recruit);
            var roles = Server.System<SharedRoleSystem>();
            var iff = Server.System<GunIFFSystem>();
            iff.SetUserFaction(recruit, "GOVFOR");
            var gun = SSpawnAtPosition("AU14TattooGun", map.GridCoords);
            var ink = SSpawnAtPosition("AU14TattooInkCartridge", map.GridCoords);
            Assert.That(Server.System<SharedStorageSystem>().Insert(gun, ink, out _), Is.True);

            void Offer() => SEntMan.EventBus.RaiseLocalEvent(gun,
                new AfterInteractEvent(artist, gun, recruit, map.GridCoords, true));

            // RuMC: GOVFOR riflemen are protected, colony administrators can be recruited.
            // Exercise actual jobs, including alternative factions and service titles, without any ID.
            foreach (var job in new[]
            {
                "AU14JobGOVFORPlatCo", "AU14JobGOVFORAdjutant", "AU14JobGOVFORPlatOp",
                "CMUJobGOVFORSeniorInstructor", "CMUJobGOVFORChiefInstructor",
                "AU14JobGOVFORadvisor", "AU14JobGOVFOROfficerIntel", "AU14JobGOVFOROfficerLogistics",
                "AU14JobGOVFOROfficerMedical", "AU14JobGOVFOROfficerMP", "AU14JobGOVFOROfficerEngi",
                "AU14JobGOVFORAuxSupportSynth", "AU14JobCivilianColonySynthetic",
                "AU14JobGOVFOROfficerIntelCMBCIU", "AU14JobGOVFORPlatOpWYPMC",
                "AU14JobOPFORPlatCo", "AU14JobOPFORAuxSupportSynth", "AU14JobGOVFORSquadRifleman",
            })
            {
                roles.MindAddJobRole(mind, silent: true, jobPrototype: job);
                Offer();
                Assert.That(SEntMan.HasComponent<TattooPendingComponent>(recruit), Is.False, job);
                roles.MindRemoveRole<JobRoleComponent>(mind);
            }

            roles.MindAddJobRole(mind, silent: true, jobPrototype: "AU14JobCivilianColonyAdministrator");
            Offer();
            Assert.That(SEntMan.HasComponent<TattooPendingComponent>(recruit), Is.True);

            // A reassignment after the offer must invalidate both acceptance and a pending do-after.
            roles.MindRemoveRole<JobRoleComponent>(mind);
            roles.MindAddJobRole(mind, silent: true, jobPrototype: "AU14JobGOVFOROfficerMedical");
            SEntMan.EventBus.RaiseLocalEvent(recruit, new TattooAcceptEvent());
            Assert.That(SEntMan.HasComponent<TattooPendingComponent>(recruit), Is.False);
            var finished = new TattooDoAfterEvent();
            var args = new DoAfterArgs(SEntMan, artist, TimeSpan.FromSeconds(10), finished, gun, recruit, gun);
            finished.DoAfter = new DoAfter(0, args, TimeSpan.Zero);
            SEntMan.EventBus.RaiseLocalEvent(gun, finished);
            Assert.That(SEntMan.GetComponent<StorageComponent>(gun).Container.ContainedEntities, Does.Contain(ink));
            Assert.That(SEntMan.HasComponent<CLFMemberComponent>(recruit), Is.False);
            Assert.That(iff.IsInFaction(recruit, "GOVFOR"), Is.True);
            Assert.That(iff.IsInFaction(recruit, "FactionCLF"), Is.False);
        });
    }
}
