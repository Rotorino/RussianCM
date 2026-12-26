using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DBundledTentsTest : GameTest
{
    [TestCase("RMCTentUNMCBigFolded", false)]
    [TestCase("RMCTentUNMCStandardMedicalFolded", true)]
    [TestCase("RMCTentUNMCStandardFolded", true)]
    [TestCase("RMCTentUNMCExtendedFolded", true)]
    public async Task CoincidentRollsSettleWhenOneIsRemoved(string second, bool onCrate)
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
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();

                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                const string owner = "RMCTentUNMCBigFolded";
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var model = catalog.Resolve(owner)!.Value.Model;
                Assert.That(model.ID, Is.EqualTo("CMU3DMapBundledTentBig"));
                var rolls = new[] { owner, second }
                    .Select(id => CEntMan.SpawnAttachedTo(id, pivot)).OrderBy(uid => uid).ToList();
                var crate = onCrate ? CEntMan.SpawnAttachedTo("RMCCrateBase", pivot) : EntityUid.Invalid;

                void CheckPile()
                {
                    offsets.Clear();
                    scene.BeginSheetContacts();
                    foreach (var uid in rolls.AsEnumerable().Reverse())
                    {
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(sprite.Offset, Is.EqualTo(Vector2.Zero));
                        var source = CEntMan.GetComponent<MetaDataComponent>(uid).EntityPrototype!.ID;
                        var roll = catalog.Resolve(source)!.Value.Model;
                        Assert.That(scene.TrySpriteParts(sprite, roll, out var parts, out _), Is.True);
                        scene.CollectSheetContact(uid, sprite, roll, pivot.Position, 0, parts);
                        if (!onCrate)
                            offsets[uid] = new Vector3(0, 0, .772f);
                    }
                    if (onCrate)
                    {
                        var support = catalog.Resolve("RMCCrateBase")!.Value.Model;
                        scene.CollectSheetContact(crate, CEntMan.GetComponent<SpriteComponent>(crate), support,
                            pivot.Position, 0, support.Parts);
                    }
                    scene.PlaceSheetPiles(offsets);
                    Assert.That(offsets.ContainsKey(crate), Is.False);
                    for (var i = 0; i < rolls.Count; i++)
                    {
                        var actual = offsets[rolls[i]];
                        Assert.That(actual.X, Is.Zero);
                        Assert.That(actual.Y, Is.Zero);
                        Assert.That(actual.Z, Is.EqualTo((onCrate ? .745f : .772f) + .342f * i).Within(.00001f));
                    }
                }

                CheckPile();
                CEntMan.DeleteEntity(rolls[1]);
                rolls.RemoveAt(1);
                CheckPile();
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task MedicalRollRequiresItsOriginalMark()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            const string owner = "RMCTentUNMCStandardMedicalFolded";
            var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
            try
            {
                var model = catalog.Resolve(owner)!.Value.Model;
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.True);
                sprites.LayerSetVisible((uid, sprite), 1, false);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                sprites.LayerSetVisible((uid, sprite), 1, true);
                sprites.LayerSetColor((uid, sprite), 1, Color.Red);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
