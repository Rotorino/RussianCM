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
public sealed class CMU3DDeckDisplayTest : GameTest
{
    [Test]
    public async Task AllSavedDisplaysSelectTheirVisibleSprite()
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
                scene.BeginSheetContacts();

                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                var displays = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                    .Where(model => model.ID.StartsWith("CMU3DDeckDisplay")).ToArray();
                Assert.That(displays, Has.Length.EqualTo(55));
                foreach (var model in displays)
                {
                    var owner = model.ReferencePrototype!;
                    var uid = CEntMan.SpawnAttachedTo(owner, new EntityCoordinates(grid.Owner, new Vector2(.5f)));
                    Assert.That(catalog.Resolve(owner)!.Value.Model.ID, Is.EqualTo(model.ID));
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                    Assert.That(parts, Is.Not.Empty, owner);
                }
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("CMUYautjaSpikeLauncherSpikeSouthOffset9x0", "CMRackRackSouth", -4, 0, .8145f)]
    [TestCase("CMUYautjaCruelStaffStaffSouthOffset0x14", "TableReinforcedPrison1tileendtableEast", 0, -3, .862f)]
    [TestCase("CMUHunterShipSleepingHellhoundNormalHellhoundSleepingSouthOffset16x16",
        "CMUYautjaHumanSkullTrophySkull2SouthOffsetNeg9xNeg3", 8, 2, 0f)]
    [TestCase("AshtrayAshtrayBorkGlSouth", "BaseItemBrokenGlassSouthOffset2x8", 0, -1, 0f)]
    [TestCase("AshtrayAshtrayBorkGlSouth", "", 0, 0, 0f)]
    public async Task DisplayOffsets(string item, string host, int dx, int dy, float height)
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
                EntityUid Register(string suffix)
                {
                    var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                    var owner = "CMUHunterShipPlaced" + suffix;
                    var uid = CEntMan.SpawnAttachedTo(owner, pivot);
                    var model = catalog.Resolve(owner)!.Value.Model;
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    scene.CollectSheetContact(uid, sprite, model, pivot.Position + model.GroundOffset, 0, model.Parts);
                    offsets[uid] = Vector3.Zero;
                    return uid;
                }

                var display = Register(item);
                if (host.Length != 0)
                    Register(host);
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[display].X, Is.EqualTo(dx / 32f).Within(.00001f));
                Assert.That(offsets[display].Y, Is.EqualTo(dy / 32f).Within(.00001f));
                Assert.That(offsets[display].Z, Is.EqualTo(height).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

}
