using System.Collections.Generic;
using System.Numerics;
using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DColonyGarmentTest : GameTest
{
    [Test]
    public async Task LooseGarmentsUseThePaintedFootprintOnEachSurface()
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
                var checks = new List<(EntityUid Uid, float Expected, string Name)>();
                void Add(string prototype, float x, float y, float start, float end)
                {
                    var position = new Vector2(x, y);
                    maps.SetTile(grid, new Vector2i((int) MathF.Floor(x), (int) MathF.Floor(y)),
                        new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                    var uid = CEntMan.SpawnAttachedTo(prototype, new EntityCoordinates(grid.Owner, position));
                    var model = catalog.Resolve(prototype)!.Value.Model;
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    scene.CollectSheetContact(uid, sprite, model, position, 0, model.Parts);
                    offsets[uid] = new Vector3(0, 0, start);
                    checks.Add((uid, end, prototype));
                }

                // Source positions and support heights from LV624 and Banerjee's Canal.
                Add("AU14CivilianJacketKhakiPufferVest", 38.405483f, -73.55929f, 0.862f, 1.01f);
                Add("AU14CivilianJacketKhakiPufferVest", 38.65822f, -73.5263f, 0.862f, 0.947f);
                Add("AU14CivilianJacketKhakiPufferVest", 38.69715f, -73.28827f, 0.862f, 0.862f);
                Add("AU14CivilianJacketKhakiPufferVest", 38.405483f, -73.32996f, 0.862f, 0.862f);
                Add("RMCJumpsuitFreelancerGreenPants", -81.63129f, 3.63057f, 0.95f, 0.95f);
                Add("RMCJumpsuitCivilianBlue", -81.38129f, 3.44307f, 0.95f, 1.011f);
                Add("RMCJumpsuitLiaisonCargoShorts", -31.28796f, 43.311302f, 0.95f, 1.02f);
                Add("RMCJumpsuitCivilianBlue", -31.38171f, 43.642624f, 0.95f, 0.95f);
                Add("RMCJumpsuitFreelancerGreenPants", -35.41296f, 43.451927f, 0.95f, 1.02f);
                Add("RMCJumpsuitWeyamart", -35.334835f, 43.623802f, 0.95f, 0.95f);
                Add("RMCJumpsuitGreySuitPants", -34.50671f, 42.592552f, 0.95f, 0.95f);
                Add("RMCJumpsuitBlackTailored", -34.553585f, 42.389427f, 0.95f, 1.02f);
                Add("RMCJumpsuitLiaisonDisco", -34.38171f, 42.389427f, 0.95f, 1.1f);
                Add("RMCCorporateDutyJacket", -34.616085f, 44.623802f, 0.95f, 0.95f);
                Add("RMCBrownWEYACoat", -34.522335f, 44.342552f, 0.95f, 1.144f);
                Add("RMCWEYARainCoat", -34.31921f, 44.576927f, 0.95f, 1.047f);
                // Same projection on a different level and a disconnected patch of the same surface.
                Add("RMCJumpsuitCivilianBlue", -81.38129f, 3.44307f, 0f, 0f);
                Add("RMCJumpsuitCivilianBlue", -80.38129f, 3.44307f, .95f, .95f);
                scene.PlaceSheetPiles(offsets);
                foreach (var (uid, expected, name) in checks)
                {
                    var offset = offsets[uid];
                    Assert.That(new Vector2(offset.X, offset.Y), Is.EqualTo(Vector2.Zero), name);
                    Assert.That(offset.Z, Is.EqualTo(expected).Within(.0001f), name);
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
