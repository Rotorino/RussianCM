using System.Linq;
using Content.IntegrationTests.Fixtures;
using Content.Server.CrewManifest;
using Content.Shared.CMU14.util;
using Content.Shared.Station.Components;
using Content.Shared.StationRecords;
using Content.Shared.StationRecords.Components;
using Content.Shared.StationRecords.Events;
using Content.Shared.Storage;
using Robust.Shared.GameObjects;
using Robust.Shared.Prototypes;

namespace Content.IntegrationTests.CMU14.Diagnostics;

public sealed class CMURoundStartRecoveryTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task RemovedStationCannotBlockNextManifest()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            EntityUid QueueStation()
            {
                var station = SEntMan.SpawnAtPosition(null, map.GridCoords);
                SEntMan.EnsureComponent<StationDataComponent>(station);
                SEntMan.EnsureComponent<StationRecordsComponent>(station);
                var removed = new RecordRemovedEvent(new StationRecordKey(1, station));
                SEntMan.EventBus.RaiseEvent(EventSource.Local, ref removed);
                return station;
            }

            var deleted = QueueStation();
            SEntMan.DeleteEntity(deleted);
            var incomplete = QueueStation();
            SEntMan.RemoveComponent<StationRecordsComponent>(incomplete);
            var active = QueueStation();
            var manifests = Server.System<CrewManifestSystem>();
            manifests.Update(0);
            manifests.Update(0);
            Assert.That(manifests.GetCrewManifest(deleted).entries, Is.Null);
            Assert.That(manifests.GetCrewManifest(incomplete).entries, Is.Null);
            Assert.That(manifests.GetCrewManifest(active).entries, Is.Not.Null);
        });
    }

    [Test]
    public async Task SecurityBeltSpawnsWithItsPistol()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var belt = SEntMan.SpawnAtPosition("CMUVP70MA6BeltPMCFilled", map.GridCoords);
            var items = SEntMan.GetComponent<StorageComponent>(belt).StoredItems.Keys;
            Assert.That(items.Select(item => SEntMan.GetComponent<MetaDataComponent>(item).EntityPrototype?.ID),
                Does.Contain("CMUWeaponPistolVP70MA6"));
        });
    }

    [Test]
    public async Task ProdigyIsHiddenFromPlatoonVotes()
    {
        await Server.WaitAssertion(() =>
        {
            var prodigy = SProtoMan.Index<PlatoonPrototype>("ProdigySF");
            Assert.That(prodigy.ShowInVote, Is.False);
        });
    }
}
