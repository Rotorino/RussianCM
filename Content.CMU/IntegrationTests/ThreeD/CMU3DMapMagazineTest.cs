using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Weapons.Ranged.Components;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DMapMagazineTest : GameTest
{
    [Test]
    public async Task GroundMagazinesFollowTheStockLoadLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            foreach (var id in new[]
            {
                "RMCMagazineSMGNailgun",
                "RMCMagazineRifleM16",
                "RMCMagazineSMGPDW90",
                "AU14MagazinePistolM48A4",
                "AU14MagazineRifleL90",
                "AU14MagazineRifleL90M",
                "AU14MagazineRifleM20A",
                "CMMagazinePistolM1984",
                "CMMagazinePistolM77AP",
                "CMMagazinePistolM88Rubber",
                "CMMagazinePistolMK80",
                "CMMagazineRifleM4SPR",
                "CMMagazineRifleM54C",
                "CMMagazineRifleM54CE2",
                "CMMagazineRifleM54CExt",
                "CMMagazineRifleM54CMK1",
                "CMMagazineSMGM63",
                "CMMagazineSMGM63Ext",
                "CMMagazineSniperM96S",
                "CMU14MagazineRifleM54CRubber",
                "CMUMagazinePistolM92X",
                "CMUMagazineRifleWEK17",
                "RMCMagazineMar50LMG",
                "RMCMagazinePistolD18",
                "RMCMagazinePistolHandcannon",
                "RMCMagazinePistolL54",
                "RMCMagazinePistolM1984Rubber",
                "RMCMagazinePistolMK45",
                "RMCMagazinePistolT73",
                "RMCMagazinePistolT74Impact",
                "RMCMagazineRifleAR10",
                "RMCMagazineRifleL42A",
                "RMCMagazineRifleMAR40",
                "RMCMagazineRifleMAR40Ext",
                "RMCMagazineRifleSSG45",
                "RMCMagazineRifleSSG45Extended",
                "RMCMagazineRifleType71",
                "RMCMagazineSMGFP9000",
                "RMCMagazineSMGMAC15Ext",
                "RMCMagazineSMGMP27",
                "RMCMagazineSMGType19",
                "RMCMagazineSMGType64",
                "RMCMagazineSMGUZIExt",
            })
            {
                var match = catalog.Resolve(id)!.Value;
                Assert.That(match.Exact, Is.True);
                var uid = CEntMan.Spawn(id, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    sprites.LayerSetVisible((uid, sprite), GunVisualLayers.Mag, true);
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var loaded, out var on), Is.True, id);
                    Assert.That(loaded, Is.EqualTo(match.Model.SpriteStates[match.Model.ReferenceState!].Frames[0].Parts));
                    scene.BeginSheetContacts();
                    var offsets = new Dictionary<EntityUid, Vector3>();
                    var stock = new List<EntityUid>();
                    try
                    {
                        for (var i = 0; i < 13; i++)
                        {
                            var copy = CEntMan.Spawn(id, MapCoordinates.Nullspace);
                            stock.Add(copy);
                            var indicator = CEntMan.GetComponent<SpriteComponent>(copy);
                            sprites.LayerSetVisible((copy, indicator), GunVisualLayers.Mag, true);
                            Assert.That(scene.TrySpriteParts(indicator, match.Model, out var parts, out _), Is.True);
                            scene.CollectSheetContact(copy, indicator, match.Model, i == 12 ? Vector2.UnitX : Vector2.Zero,
                                0, parts);
                            offsets[copy] = new Vector3(0, 0, .95f);
                        }
                        scene.PlaceSheetPiles(offsets);
                        Assert.That(offsets[stock[12]].Z, Is.EqualTo(.95f));
                        var step = loaded.Max(p => p.Max.Z) + .002f;
                        var heights = stock.Take(12).Select(copy => offsets[copy].Z).Order().ToArray();
                        for (var j = 0; j < 12; j++)
                            Assert.That(heights[j], Is.EqualTo(.95f + j * step).Within(.00001f), id);
                    }
                    finally
                    {
                        scene.BeginSheetContacts();
                        foreach (var copy in stock)
                            CEntMan.DeleteEntity(copy);
                    }
                    sprites.LayerSetVisible((uid, sprite), GunVisualLayers.Mag, false);
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var empty, out var off), Is.True, id);
                    Assert.That(off, Is.Not.EqualTo(on));
                    Assert.That(empty, Is.EqualTo(match.Model.SpriteStates.Single(pair => pair.Key != match.Model.ReferenceState).Value.Frames[0].Parts));
                    sprites.LayerSetVisible((uid, sprite), GunVisualLayers.Mag, true);
                    sprites.LayerSetColor((uid, sprite), 1, Color.Red);
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
                    sprites.LayerSetColor((uid, sprite), 1, Color.White);
                    sprites.LayerSetVisible((uid, sprite), GunVisualLayers.Base, false);
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}
