using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DQuickGauzeTest : GameTest
{
    [Test]
    public async Task RackPacketsSettleWhenOneIsRemoved()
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
                const string packet = "AU14HemostaticGauzePacket";
                var pivot = new Vector2(.5f, .5f);
                EntityUid Spawn(string owner, Vector2 relative)
                {
                    return CEntMan.SpawnAttachedTo(owner, new EntityCoordinates(grid.Owner, pivot + relative));
                }
                var rack = Spawn("CMRack", Vector2.Zero);
                var low = Spawn(packet, new Vector2(-.166183f, .108771f));
                var mid = Spawn(packet, new Vector2(.146317f, .087938f));
                var high = Spawn(packet, new Vector2(-.08285f, -.099562f));

                void Check(bool full)
                {
                    scene.BeginSheetContacts();
                    offsets.Clear();
                    void Add(EntityUid uid, string owner, Vector2 relative)
                    {
                        var model = catalog.Resolve(owner)!.Value.Model;
                        var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                        scene.CollectSheetContact(uid, sprite, model, pivot + relative, 0, model.Parts);
                        offsets[uid] = owner == packet ? new Vector3(0, 0, .95f) : Vector3.Zero;
                    }
                    Add(rack, "CMRack", Vector2.Zero);
                    Add(high, packet, new Vector2(-.08285f, -.099562f));
                    if (full)
                        Add(mid, packet, new Vector2(.146317f, .087938f));
                    Add(low, packet, new Vector2(-.166183f, .108771f));
                    scene.PlaceSheetPiles(offsets);
                    Assert.That(offsets[low].Z, Is.EqualTo(.95f).Within(.00001f));
                    Assert.That(offsets[high].Z, Is.EqualTo(full ? 1.06f : 1.005f).Within(.00001f));
                }
                Check(true);
                CEntMan.DeleteEntity(mid);
                Check(false);
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

}
