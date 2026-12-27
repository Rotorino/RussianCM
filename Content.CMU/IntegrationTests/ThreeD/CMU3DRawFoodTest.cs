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
public sealed class CMU3DRawFoodTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task BosenmoriRawCutsRetainInitializedFramesAndPivots()
    {
        var expected = Enumerable.Range(48035, 17).ToHashSet();
        var cuts = new Dictionary<int, NetEntity>();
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
                while (query.MoveNext(out var uid, out var saved, out var xform))
                {
                    if (xform.MapUid != root || !expected.Contains(saved.Uid))
                        continue;
                    Server.System<PvsOverrideSystem>().AddSessionOverride(uid, ServerSession!);
                    cuts.Add(saved.Uid, SEntMan.GetNetEntity(uid));
                }
                Assert.That(cuts.Keys, Is.EquivalentTo(expected));
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var transforms = Client.System<SharedTransformSystem>();
                var offsets = new Dictionary<EntityUid, Vector3>();
                var positions = new Dictionary<EntityUid, Vector2>();
                scene.BeginSheetContacts();
                try
                {
                    foreach (var (saved, net) in cuts)
                    {
                        var uid = CEntMan.GetEntity(net);
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        var proto = CEntMan.GetComponent<MetaDataComponent>(uid).EntityPrototype!.ID;
                        var model = catalog.Resolve(proto)!.Value.Model;
                        var state = saved switch
                        {
                            48036 or 48037 => "plant",
                            48038 => "corgi",
                            >= 48048 => "bear",
                            _ => "plain"
                        };
                        Assert.That(sprite.Offset, Is.EqualTo(Vector2.Zero), $"Saved cut {saved}");
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var pose), Is.True, proto);
                        Assert.That(pose, Does.StartWith(state + ":0"), proto);
                        var (position, rotation) = transforms.GetWorldPositionRotation(CEntMan.GetComponent<TransformComponent>(uid));
                        positions.Add(uid, position);
                        scene.CollectSheetContact(uid, sprite, model, position, (float)rotation.Theta, parts);
                    }
                    scene.PlaceSheetPiles(offsets);
                    var piles = positions.GroupBy(e => e.Value).ToArray();
                    Assert.That(piles.Select(p => p.Count()), Is.EquivalentTo(new[] { 5, 6, 6 }));
                    foreach (var pile in piles)
                    {
                        var previous = -1f;
                        foreach (var uid in pile.Select(p => p.Key).OrderBy(u => CEntMan.GetComponent<SpriteComponent>(u).RenderOrder).ThenBy(u => u.Id))
                        {
                            Assert.That(offsets[uid].Z, Is.GreaterThan(previous));
                            previous = offsets[uid].Z;
                        }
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
