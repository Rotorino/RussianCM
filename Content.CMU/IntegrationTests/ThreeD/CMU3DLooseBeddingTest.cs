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
public sealed class CMU3DLooseBeddingTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task BrownLinenRestsAbovePatternedSheets()
    {
        const string deck = "BosenmoriBashoMultiZ0";
        var pairs = new[] { (43648, 43650), (43649, 43655), (44035, 43657) };
        var expected = pairs.SelectMany(pair => new[] { pair.Item1, pair.Item2 }).ToHashSet();
        var linens = new Dictionary<int, NetEntity>();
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
                    linens.Add(saved.Uid, SEntMan.GetNetEntity(uid));
                }
                Assert.That(linens.Keys, Is.EquivalentTo(expected));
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
                foreach (var (saved, net) in linens)
                {
                    var uid = CEntMan.GetEntity(net);
                    var owner = CEntMan.GetComponent<MetaDataComponent>(uid).EntityPrototype!.ID;
                    var match = catalog.Resolve(owner)!.Value;
                    Assert.That(match.Exact, Is.True);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(sprite.Offset, Is.EqualTo(Vector2.Zero), $"Saved sheet {saved}");
                    var position = CEntMan.GetComponent<TransformComponent>(uid).LocalPosition;
                    scene.CollectSheetContact(uid, sprite, match.Model, position, 0, match.Model.Parts);
                    offsets[uid] = new Vector3(0, 0, .388f);
                }
                scene.PlaceSheetPiles(offsets);
                foreach (var (pattern, brown) in pairs)
                {
                    var lower = CEntMan.GetEntity(linens[pattern]);
                    var upper = CEntMan.GetEntity(linens[brown]);
                    Assert.That(offsets[lower].Z, Is.EqualTo(.388f).Within(.0001));
                    Assert.That(offsets[upper].Z, Is.GreaterThan(.47f));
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
