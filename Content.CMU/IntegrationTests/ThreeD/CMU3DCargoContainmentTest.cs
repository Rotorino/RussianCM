using System.Collections.Generic;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Storage.Components;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Components;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCargoContainmentTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = false, Dirty = true };

    [Test]
    public Task BosenmoriClosetsCollectTheFifteenSavedVests() => CheckStoredItems(
        "/Maps/CMU14/Planets/BosenmoriBasho/BosenmoriBashoMultiZ0.yml", "CMClosetBase",
        [47618,47619,47620,47621,47622,47623,47624,47625,47626,47627,47628,47629,47630,47631,48807]);

    [Test]
    public Task CorsatWardrobeCollectsBothRebreathers() => CheckStoredItems(
        "/Maps/CMU14/Planets/CorsatStation/corsat.yml", "CMWardrobeWhite", [10869,10870]);

    private async Task CheckStoredItems(string path, string hostPrototype, HashSet<int> expected)
    {
        EntityUid map = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var options = DeserializationOptions.Default with { InitializeMaps = true, StoreYamlUids = true };
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(
                    new ResPath(path),
                    out var loaded, out _, options), Is.True);
                map = loaded!.Value.Owner;
            });
            await Pair.RunTicksSync(3);
            await Server.WaitAssertion(() =>
            {
                var seen = new HashSet<int>();
                var query = SEntMan.AllEntityQueryEnumerator<YamlUidComponent, TransformComponent>();
                while (query.MoveNext(out var uid, out var saved, out var transform))
                {
                    if (transform.MapUid != map || !expected.Contains(saved.Uid))
                        continue;
                    Assert.That(SEntMan.GetComponent<MetaDataComponent>(transform.ParentUid).EntityPrototype?.ID,
                        Is.EqualTo(hostPrototype), $"Saved item {saved.Uid}");
                    var storage = SEntMan.GetComponent<EntityStorageComponent>(transform.ParentUid);
                    Assert.That(storage.Contents.Contains(uid), Is.True);
                    Assert.That(storage.Contents.ShowContents, Is.False);
                    seen.Add(saved.Uid);
                }
                Assert.That(seen, Is.EquivalentTo(expected));
            });
        }
        finally
        {
            if (map.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(map));
        }
    }
}
