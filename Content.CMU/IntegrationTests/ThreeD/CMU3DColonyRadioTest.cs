using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Components;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DColonyRadioTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("BosenmoriBashoMultiZ-1", 116683, 116684, 116685)]
    [TestCase("BosenmoriBashoMultiZ0", 48893, 45944, 45945)]
    public async Task SavedRadioOffsetsFollowTheInitializedClient(string deck, int first, int second, int third)
    {
        var expected = new HashSet<int> { first, second, third };
        var radios = new Dictionary<int, NetEntity>();
        EntityUid root = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var options = DeserializationOptions.Default with { InitializeMaps = true, StoreYamlUids = true };
                var path = new ResPath($"/Maps/CMU14/Planets/BosenmoriBasho/{deck}.yml");
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(path, out var map, out _, options), Is.True);
                root = map!.Value.Owner;
                var query = SEntMan.AllEntityQueryEnumerator<YamlUidComponent, TransformComponent>();
                while (query.MoveNext(out var uid, out var saved, out var xform))
                {
                    if (xform.MapUid != root || !expected.Contains(saved.Uid))
                        continue;
                    Server.System<PvsOverrideSystem>().AddSessionOverride(uid, ServerSession!);
                    radios.Add(saved.Uid, SEntMan.GetNetEntity(uid));
                }
                Assert.That(radios.Keys, Is.EquivalentTo(expected));
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DHandRMCRadioHandheldColonyOffCloud");
                var scene = Client.System<CMU3DLiveSceneSystem>();
                foreach (var (saved, net) in radios)
                {
                    var uid = CEntMan.GetEntity(net);
                    Assert.That(CEntMan.GetComponent<MetaDataComponent>(uid).EntityPrototype?.ID, Is.EqualTo("RMCRadioHandheldColony"));
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(sprite.Offset, Is.EqualTo(Vector2.Zero), $"Saved radio {saved}");
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out var key), Is.True);
                    Assert.That(key, Does.StartWith("walkietalkie:"));
                }
            });
        }
        finally
        {
            if (root.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(root));
        }
    }

    [Test]
    public async Task ThreeColonyRadiosRestInStockDrawOrder()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var maps = Client.System<SharedMapSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DHandRMCRadioHandheldColonyOffCloud");
                var resting = CProtoMan.Index<CMU3DModelPrototype>(model.ID + "Resting");
                var radios = new List<EntityUid>();
                for (var i = 0; i < 3; i++)
                    radios.Add(CEntMan.SpawnAttachedTo("RMCRadioHandheldColony", pivot));
                scene.BeginSheetContacts();
                var clip = resting.SpriteStates["walkietalkie"];
                for (var i = radios.Count - 1; i >= 0; i--)
                {
                    var uid = radios[i];
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Client.System<SpriteSystem>().LayerSetAnimationTime((uid, sprite), 0, clip.Delays.Take(i).Sum() + .001f);
                    Assert.That(scene.TrySpriteParts(sprite, resting, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(clip.Frames[i].Parts));
                    scene.CollectSheetContact(uid, sprite, model, pivot.Position, 0, parts, hasRadio: true);
                }
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.PlaceSheetPiles(offsets);
                radios.Sort();
                for (var i = 0; i < radios.Count; i++)
                    Assert.That(Vector3.Distance(offsets[radios[i]], new Vector3(0, 0, i * .156f)), Is.LessThan(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("RMCRadioHandheldColony")]
    [TestCase("RMCRadioHandheldColonyOff")]
    public async Task ColonyRadioFollowsAllThreeStockFrames(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var match = catalog.Resolve(prototype)!.Value;
            Assert.That(match.Exact, Is.True);
            var clip = match.Model.SpriteStates["walkietalkie"];
            Assert.That(clip.Frames.Count, Is.EqualTo(3));
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                Assert.That(sprite.Offset, Is.EqualTo(Vector2.Zero));
                for (var i = 0; i < clip.Frames.Count; i++)
                {
                    sprites.LayerSetAnimationTime((uid, sprite), 0, clip.Delays.Take(i).Sum() + .001f);
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(clip.Frames[i].Parts));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
