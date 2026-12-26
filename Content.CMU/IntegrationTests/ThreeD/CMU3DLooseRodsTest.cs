using System.Collections.Generic;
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
public sealed class CMU3DLooseRodsTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase(65.53655f, 46.76827f, 65.34938f, 46.377453f)]
    [TestCase(50.525505f, 35.39445f, 50.151978f, 35.28954f)]
    public async Task FortMcNeilGlassRestsOnLooseRod(float rodX, float rodY, float glassX, float glassY)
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
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                EntityUid Place(string proto, string modelId, Vector2 position)
                {
                    var uid = CEntMan.SpawnAttachedTo(proto, new EntityCoordinates(grid.Owner, position));
                    var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    scene.CollectSheetContact(uid, sprite, model, position, 0, model.Parts);
                    offsets[uid] = Vector3.Zero;
                    return uid;
                }
                var rod = Place("CMRodMetal1", "CMU3DMaterialLeisureMetalRods1Cloud", new(rodX, rodY));
                var glass = Place("CMShardGlass", "CMU3DReduxCMShardGlass", new(glassX, glassY));
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[rod], Is.EqualTo(Vector3.Zero));
                Assert.That(offsets[glass].Z, Is.EqualTo(.057f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task BosenmoriLooseRodsUseInitializedStackLayerAndPivot()
    {
        var expected = new HashSet<int> { 48917, 48918, 49023, 49028 };
        var rods = new Dictionary<int, NetEntity>();
        EntityUid root = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var options = DeserializationOptions.Default with { InitializeMaps = true, StoreYamlUids = true };
                var path = new ResPath("/Maps/CMU14/Planets/BosenmoriBasho/BosenmoriBashoMultiZ0.yml");
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(path, out var map, out _, options), Is.True);
                root = map!.Value.Owner;
                var query = SEntMan.AllEntityQueryEnumerator<YamlUidComponent, TransformComponent>();
                while (query.MoveNext(out var uid, out var saved, out var transform))
                {
                    if (transform.MapUid != root || !expected.Contains(saved.Uid))
                        continue;
                    Server.System<PvsOverrideSystem>().AddSessionOverride(uid, ServerSession!);
                    rods.Add(saved.Uid, SEntMan.GetNetEntity(uid));
                }
                Assert.That(rods.Keys, Is.EquivalentTo(expected));
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMaterialLeisureMetalRods1Cloud");
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var transforms = Client.System<SharedTransformSystem>();
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                try
                {
                    foreach (var (saved, net) in rods)
                    {
                        var uid = CEntMan.GetEntity(net);
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(sprite.Offset, Is.EqualTo(Vector2.Zero), $"Saved rod bundle {saved}");
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var state), Is.True);
                        Assert.That(state, Does.StartWith("rods_5:"));
                        var (position, rotation) = transforms.GetWorldPositionRotation(CEntMan.GetComponent<TransformComponent>(uid));
                        scene.CollectSheetContact(uid, sprite, model, position, (float) rotation.Theta, parts);
                        offsets[uid] = new(0, 0, .867f);
                    }
                    scene.PlaceSheetPiles(offsets);
                    foreach (var (a, b) in new[] { (48917, 48918), (49028, 49023) })
                    {
                        var first = CEntMan.GetEntity(rods[a]);
                        var second = CEntMan.GetEntity(rods[b]);
                        var firstSprite = CEntMan.GetComponent<SpriteComponent>(first);
                        var secondSprite = CEntMan.GetComponent<SpriteComponent>(second);
                        Assert.That(firstSprite.RenderOrder, Is.EqualTo(secondSprite.RenderOrder));
                        var (low, high) = first.Id < second.Id ? (first, second) : (second, first);
                        Assert.That(offsets[low].Z, Is.EqualTo(.867f).Within(.00001f));
                        Assert.That(offsets[high].Z, Is.EqualTo(.924f).Within(.00001f));
                    }
                }
                finally
                {
                    scene.BeginSheetContacts();
                }
            });
        }
        finally
        {
            if (root.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(root));
        }
    }
}
