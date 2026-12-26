using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Atmos;
using Content.Shared.Atmos.Piping;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.SubFloor;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DGasPipeTest : GameTest
{
    [Test]
    public async Task HybrisaCrossingFollowsSpriteOrderAndKeepsItsEndConnection()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog=new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(),_=>null);
            var scene=Client.System<CMU3DLiveSceneSystem>();
            var appearance=Client.System<AppearanceSystem>();
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var tiles = Client.ResolveDependency<ITileDefinitionManager>();
                maps.SetTile(grid, Vector2i.Zero, new Tile(tiles["Plating"].TileId));
                var cell = new EntityCoordinates(grid, new System.Numerics.Vector2(.5f));
                var first = CEntMan.SpawnAttachedTo("CMUGasPipeStraight", cell);
                var second = CEntMan.SpawnAttachedTo("CMUGasPipeStraight", cell);
                Assert.That(CEntMan.GetComponent<TransformComponent>(first).Coordinates, Is.EqualTo(cell));
                Assert.That(CEntMan.GetComponent<TransformComponent>(second).Coordinates, Is.EqualTo(cell));
                var firstSprite=CEntMan.GetComponent<SpriteComponent>(first);
                var secondSprite=CEntMan.GetComponent<SpriteComponent>(second);
                var yaw=-MathF.PI/2;
                CEntMan.System<SharedTransformSystem>().SetLocalRotation(first,new Angle(yaw));
                foreach (var (uid,sprite,mask) in new[] {(first,firstSprite,4),(second,secondSprite,1)})
                {
                    appearance.SetData(uid,SubFloorVisuals.Covered,false);
                    appearance.SetData(uid,PipeVisuals.VisualState,mask);
                    appearance.OnChangeData(uid,sprite);
                }
                var model=catalog.Resolve("CMUGasPipeStraight")!.Value.Model;
                foreach (var (firstOrder, secondOrder, firstOnTop) in new[]
                         {
                             (0u, 1u, false),
                             (2u, 1u, true),
                             (0u, 0u, first.CompareTo(second) > 0)
                         })
                {
                    firstSprite.RenderOrder = firstOrder;
                    secondSprite.RenderOrder = secondOrder;
                    scene.RankGasPipes(catalog,[second,first]);
                    foreach (var (uid,sprite,angle,raised) in new[]
                             {(first,firstSprite,yaw,firstOnTop),(second,secondSprite,0f,!firstOnTop)})
                    {
                        Assert.That(scene.TryGasPipe(catalog,uid,sprite,model,angle,out var parts,out _),Is.True);
                        var shaft=parts.First(p=>p.Label.EndsWith("barrel"));
                        Assert.That(shaft.Min.Z,Is.EqualTo(raised ? .16f : 0f).Within(.00001f));
                        var coupling=parts.SingleOrDefault(p=>p.Label=="Crossover coupling");
                        if (raised)
                        {
                            Assert.That(coupling,Is.Not.Null);
                            Assert.That(coupling!.Min.Z,Is.LessThan(.08f));
                            Assert.That(coupling.Max.Z,Is.GreaterThan(.16f));
                        }
                        else Assert.That(coupling,Is.Null);
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("CMUPipeRiserUp", 4, "CMU3DMapGasSleeve0West", false)]
    [TestCase("CMUPipeRiserDown", 2, "CMU3DMapGasSleeve0South", false)]
    [TestCase("CMUGasPipeStraight", 4, "CMU3DMapGasSleeve0West", true)]
    [TestCase("CMUGasPipeBendAlt2", 2 << 8, "CMU3DMapGasSleeve2South", false)]
    [TestCase("CMUGasPipeManifold", 1 | (2 << 4), "CMU3DMapGasManifoldSleeve1South", false)]
    public async Task PipeFollowsCoverPaintAndConnectionLayers(string prototype, int mask, string sleeve, bool rotated)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog=new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(),_=>null);
            var yaw=rotated ? MathF.PI/2 : 0;
            var model=catalog.WithDirection(catalog.Resolve(prototype),yaw)!.Value.Model;
            var scene=Client.System<CMU3DLiveSceneSystem>();
            var appearance=Client.System<AppearanceSystem>();
            var uid=CEntMan.Spawn(prototype,MapCoordinates.Nullspace);
            try
            {
                CEntMan.System<SharedTransformSystem>().SetLocalRotation(uid,new Angle(yaw));
                var sprite=CEntMan.GetComponent<SpriteComponent>(uid);
                appearance.SetData(uid,SubFloorVisuals.Covered,false);
                appearance.SetData(uid,PipeColorVisuals.Color,Color.Blue);
                appearance.SetData(uid,PipeVisuals.VisualState,mask);
                appearance.OnChangeData(uid,sprite);
                Assert.That(scene.TryGasPipe(catalog,uid,sprite,model,yaw,out var joined,out var key),Is.True);
                Assert.That(key,Does.Contain(sleeve));
                Assert.That(joined.All(p=>p.Color.R==0 && p.Color.G==0),Is.True);
                appearance.SetData(uid,PipeVisuals.VisualState,0);
                appearance.OnChangeData(uid,sprite);
                Assert.That(scene.TryGasPipe(catalog,uid,sprite,model,yaw,out var open,out _),Is.True);
                Assert.That(open.Count,Is.LessThan(joined.Count));
                appearance.SetData(uid,SubFloorVisuals.Covered,true);
                appearance.OnChangeData(uid,sprite);
                Assert.That(scene.TryGasPipe(catalog,uid,sprite,model,yaw,out _,out _),Is.False);
                appearance.SetData(uid,SubFloorVisuals.ScannerRevealed,true);
                appearance.OnChangeData(uid,sprite);
                Assert.That(scene.TryGasPipe(catalog,uid,sprite,model,yaw,out _,out _),Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
