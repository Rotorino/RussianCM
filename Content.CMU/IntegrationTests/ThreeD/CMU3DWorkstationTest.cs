using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DWorkstationTest : GameTest
{
    [Test]
    public async Task WorkstationPowerScreenAndCover()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(models, _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var owners = models.Where(m => m.ID.StartsWith("CMU3DMapWorkstation", StringComparison.Ordinal))
                .SelectMany(m => m.SourcePrototypes).ToArray();
            Assert.That(owners, Has.Length.EqualTo(37));
            foreach (var name in owners)
            {
                var uid = CEntMan.Spawn(name, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    sprites.LayerSetVisible((uid, sprite), 4, false);
                    foreach (var powered in new[] { false, true })
                    {
                        sprites.LayerSetVisible((uid, sprite), 2, powered);
                        sprite.LayerSetShader(2, "unshaded");
                        sprite.LayerSetShader(3, powered ? "unshaded" : "shaded");
                        for (var i = 0; i < 4; i++)
                        {
                            var match = catalog.WithDirection(catalog.Resolve(name), i * MathF.PI / 2);
                            Assert.That(match?.Exact, Is.True, name);
                            var model = match!.Value.Model;
                            var pose = model.SpriteStates[powered ? model.ReferenceState! : "computer"];
                            for (var frame = 0; frame < pose.Frames.Count; frame++)
                            {
                                if (powered)
                                    sprites.LayerSetAnimationTime((uid, sprite), 2, pose.Delays.Take(frame).Sum() + .001f);
                                Assert.That(scene.TryWorkstationParts(uid, sprite, model, out var parts, out _), Is.True, name);
                                Assert.That(parts, Is.SameAs(pose.Frames[frame].Parts));
                            }
                        }
                    }
                    sprites.LayerSetVisible((uid, sprite), 4, true);
                    Assert.That(scene.TryWorkstationParts(uid, sprite, catalog.Resolve(name)!.Value.Model,
                        out _, out _), Is.False, name);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [TestCase(-90)]
    [TestCase(90)]
    [TestCase(180)]
    public async Task DirectionalWindowClearsStationHousing(int degrees)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var maps = CEntMan.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var desk = CEntMan.SpawnAttachedTo("ComputerResearchAndDevelopment", pivot);
                var window = CEntMan.SpawnAttachedTo("UraniumReinforcedWindowDirectional", pivot);
                var machine = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapWorkstationRdcompSouth");
                var glass = CProtoMan.Index<CMU3DModelPrototype>("CMU3DEdgeUraniumReinforcedWindowDirectional");
                var xform = Client.System<SharedTransformSystem>();
                xform.SetLocalRotation(window, Angle.FromDegrees(degrees));
                var sprite = CEntMan.GetComponent<SpriteComponent>(window);
                var yaw = CMU3DSceneLayout.RenderYaw(glass, (float)xform.GetWorldRotation(window).Theta,
                    sprite.NoRotation, sprite.SnapCardinals);
                var x = MathF.Sin(yaw);
                var y = -MathF.Cos(yaw);
                var edge = machine.Parts.Max(p => p.Max.X);
                Assert.That(edge, Is.EqualTo(14f/32));
                var scene = Client.System<CMU3DLiveSceneSystem>();
                scene.CollectCryoWindow(window, glass.ID, pivot.Position, yaw, map);
                scene.CollectCryoWindow(desk, machine.ID, pivot.Position, 0, map);
                var inward = new Vector2(-x, -y);
                foreach (var part in glass.Parts)
                {
                    var mid = (part.Min + part.Max) / 2;
                    var world = pivot.Position + mid.X * new Vector2(-y, x) + mid.Y * inward;
                    var box = new CMU3DSceneBox(new Vector3(world, mid.Z), (part.Max-part.Min)/2, yaw, part.Color, window);
                    var fitted = scene.FitCryoWindow(box);
                    var depth = Vector2.Dot(new Vector2(fitted.Center.X, fitted.Center.Y) - pivot.Position, inward);
                    if (part.Min.Y == -.5f)
                        Assert.That(depth - fitted.HalfSize.Y, Is.EqualTo(part.Min.Y).Within(1e-5));
                    if (degrees != 180)
                        Assert.That(-depth - fitted.HalfSize.Y - edge, Is.GreaterThanOrEqualTo(.00199f));
                    Assert.That(fitted.HalfSize.Y, Is.Positive);
                    if (degrees == 180)
                        Assert.That(fitted, Is.EqualTo(box));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}
