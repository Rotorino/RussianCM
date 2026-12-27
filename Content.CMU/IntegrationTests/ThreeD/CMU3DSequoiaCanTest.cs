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
public sealed class CMU3DSequoiaCanTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase(-1)]
    [TestCase(0)]
    public async Task BosenmoriOffsetCansUseInitializedSprite(int deck)
    {
        HashSet<int> expected = deck == -1 ? [116941, 124700, 124701] : [45770, 39966, 45769, 39544, 39967];
        var cans = new Dictionary<int, NetEntity>();
        EntityUid root = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var options = DeserializationOptions.Default with { InitializeMaps = true, StoreYamlUids = true };
                var path = new ResPath($"/Maps/CMU14/Planets/BosenmoriBasho/BosenmoriBashoMultiZ{deck}.yml");
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(path, out var map, out _, options), Is.True);
                root = map!.Value.Owner;
                var query = SEntMan.AllEntityQueryEnumerator<YamlUidComponent, TransformComponent>();
                while (query.MoveNext(out var uid, out var saved, out var xform))
                {
                    if (xform.MapUid != root || !expected.Contains(saved.Uid))
                        continue;
                    Server.System<PvsOverrideSystem>().AddSessionOverride(uid, ServerSession!);
                    cans.Add(saved.Uid, SEntMan.GetNetEntity(uid));
                }
                Assert.That(cans.Keys, Is.EquivalentTo(expected));
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                try
                {
                    foreach (var (saved, net) in cans)
                    {
                        var uid = CEntMan.GetEntity(net);
                        var proto = CEntMan.GetComponent<MetaDataComponent>(uid).EntityPrototype!.ID;
                        var match = catalog.Resolve(proto)!.Value;
                        Assert.That(match.Exact, Is.True);
                        Assert.That(match.Model.ID, Is.EqualTo("CMU3DMapSequoiaBeerCan"));
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(sprite.Offset, Is.EqualTo(Vector2.Zero), $"Saved can {saved}");
                        Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out var state), Is.True);
                        Assert.That(state, Does.StartWith("icon:0"));
                        var xform = CEntMan.GetComponent<TransformComponent>(uid);
                        var (position, rotation) = Client.System<SharedTransformSystem>().GetWorldPositionRotation(xform);
                        scene.CollectSheetContact(uid, sprite, match.Model, position, (float) rotation.Theta, parts);
                        offsets.Add(uid, Vector3.Zero);
                    }
                    scene.PlaceSheetPiles(offsets);
                    var pairs = deck == -1 ? new[] { (124700, 124701) } : new[] { (45769, 45770), (39966, 39967) };
                    foreach (var (a, b) in pairs)
                    {
                        var first = offsets[CEntMan.GetEntity(cans[a])];
                        var second = offsets[CEntMan.GetEntity(cans[b])];
                        Assert.That(first.X, Is.Zero);
                        Assert.That(first.Y, Is.Zero);
                        Assert.That(second.X, Is.Zero);
                        Assert.That(second.Y, Is.Zero);
                        Assert.That(System.Math.Abs(first.Z - second.Z), Is.EqualTo(.65865f).Within(.00001f));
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
