using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Medical.IV;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DDialysisTest : GameTest
{
    [Test]
    public async Task UnhookedChargeAndEffectOwnership()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var sprites = Client.System<SpriteSystem>();
            const string proto = "RMCPortableDialysis";
            var model = catalog.Resolve(proto)!.Value.Model;
            var uid = CEntMan.Spawn(proto, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var level in System.Enum.GetValues<DialysisBatteryLevel>())
                {
                    appearance.SetData(uid, DialysisVisuals.BatteryLevel, level);
                    appearance.OnChangeData(uid, sprite);
                    var state = "battery" + new[] { 0, 15, 30, 45, 60, 85, 100 }[(int)level];
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames[0].Parts));
                }
                sprites.LayerSetVisible((uid,sprite), 2, true);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                sprites.LayerSetVisible((uid,sprite), 2, false);
                sprites.LayerSetRsiState((uid,sprite), 1, "hooked");
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                sprites.LayerSetRsiState((uid,sprite), 1, "unhooked");
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.True);
                sprites.LayerSetColor((uid,sprite), 5, Color.Red);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task DeskStackUsesGridCellAcrossCameraOrigins()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var items = new[] {
                    ("CMTableAlmayer", new Vector2(.5f,.5f)),
                    ("AU14CMDefibrillator", new Vector2(.435571f,.79417f)),
                    ("RMCPortableDialysis", new Vector2(.794946f,.403545f)),
                    ("RMCPortableDialysis", new Vector2(.748071f,.341045f)),
                };
                var ids = new List<EntityUid>();
                foreach (var (owner, point) in items)
                    ids.Add(CEntMan.SpawnAttachedTo(owner, new EntityCoordinates(grid.Owner, point)));
                foreach (var origin in new[] { Vector2.Zero, new Vector2(.76f,.37f) })
                {
                    var offsets = new Dictionary<EntityUid,Vector3>();
                    scene.BeginSheetContacts();
                    for (var i = 0; i < items.Length; i++)
                    {
                        var (owner, point) = items[i];
                        var model = catalog.Resolve(owner)!.Value.Model;
                        var uid = ids[i];
                        scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model,
                            point - origin, 0, model.Parts);
                        if (i > 0)
                            offsets[uid] = new Vector3(0,0,.862f);
                    }
                    scene.PlaceSheetPiles(offsets);
                    for (var i = 2; i < items.Length; i++)
                    {
                        var offset = offsets[ids[i]];
                        Assert.That(offset.X + items[i].Item2.X, Is.EqualTo(.5f).Within(.00001));
                        Assert.That(offset.Y + items[i].Item2.Y, Is.EqualTo(.21875f).Within(.00001));
                        Assert.That(offset.Z, Is.EqualTo(i == 2 ? .862f : 1.036f).Within(.00001));
                    }
                }
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}
