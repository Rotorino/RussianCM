using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.SurveillanceCamera;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DShipCameraTest : GameTest
{
    // Hopes Retreat deck 0 UIDs 777 and 10075, deck +1 UIDs 1117 and 1149.
    [TestCase("North","CMU3DColonyGlazingBunker",8,-.00625f)]
    [TestCase("North","CMU3DColonyGlazingHangar",12,.06575f)]
    [TestCase("East","CMU3DContainmentEast",-1,-.27625f)]
    public async Task ColonyCameraMountTouchesFixedOrConnectedBacking(string direction,string backingId,int mask,float correction)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var camera = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapColonyCamera"+direction);
            var backing = CProtoMan.Index<CMU3DModelPrototype>(backingId);
            IReadOnlyList<CMU3DModelPart> support = mask < 0 ? backing.Parts :
                CMU3DSceneLayout.ConnectedParts(backing.Parts,mask,backing.SupportSurface,backing.ConnectionEndInset);
            var foot = direction=="East" ? 9 : 13;
            var sourceOffset = foot/32f-camera.SourceSpriteOffset.Y-.522f;
            var maps=CEntMan.System<SharedMapSystem>();
            var map=maps.CreateMap(out var mapId);
            try
            {
                var grid=maps.CreateGridEntity(mapId);
                var tile=new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                for (var x=-1;x<=1;x++)
                for (var y=0;y<=1;y++)
                    maps.SetTile(grid,new Vector2i(x,y),tile);
                var center=new EntityCoordinates(grid.Owner,new Vector2(.5f,.5f));
                var normal=direction=="East" ? Vector2.UnitX : Vector2.UnitY;
                var wall=center.Offset(normal);
                CEntMan.SpawnAttachedTo(backing.ReferencePrototype,wall);
                if (mask>=0)
                {
                    CEntMan.SpawnAttachedTo(backing.ReferencePrototype,wall.Offset(-Vector2.UnitX));
                    if ((mask & 4)!=0)
                        CEntMan.SpawnAttachedTo(backing.ReferencePrototype,wall.Offset(Vector2.UnitX));
                }
                var cam=CEntMan.SpawnAttachedTo("CMUSurveillanceCameraColonyWEYU",center);
                var facing=direction=="East" ? MathF.PI/2 : MathF.PI;
                CEntMan.System<SharedTransformSystem>().SetLocalRotation(cam,new Angle(facing));
                var catalog=new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(),_=>null);
                var shift=Client.System<CMU3DLiveSceneSystem>().CameraMountOffset(catalog,cam,camera,facing,out var ahead);
                Assert.That(ahead,Is.True);
                Assert.That(Vector2.Distance(shift,normal*(sourceOffset+correction)),Is.LessThan(.00001f));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
            foreach (var gridYaw in new[] {0f,.37f})
            {
                var facing = gridYaw + (direction=="East" ? MathF.PI/2 : MathF.PI);
                var normal = new Vector2(MathF.Sin(facing),-MathF.Cos(facing));
                var delta = normal*(1-sourceOffset);
                foreach (var state in camera.SpriteStates.Values)
                foreach (var frame in state.Frames)
                {
                    var parts = CMU3DLiveSceneSystem.ReverseCameraDepth(frame.Parts,camera.ReferenceDirection);
                    var distance = CMU3DLiveSceneSystem.CameraBackingTravel(parts,gridYaw,support,gridYaw,delta,facing);
                    Assert.That(distance,Is.EqualTo(correction).Within(.00001f));
                    var residual = CMU3DLiveSceneSystem.CameraBackingTravel(parts,gridYaw,support,gridYaw,
                        delta-distance*normal,facing);
                    Assert.That(residual,Is.EqualTo(0).Within(.00001f));
                }
            }
        });
    }

    [Test]
    public async Task ColonyCameraFollowsItsNetworkVisualizer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var appearance = Client.System<AppearanceSystem>();
            foreach (var network in new[] { "WEYU", "CMB", "GOVFOR" })
            {
                var prototype = "CMUSurveillanceCameraColony" + network;
                var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var match = catalog.Resolve(prototype);
                    Assert.That(match?.Model.ID, Is.EqualTo("CMU3DMapColonyCameraSouth"));
                    foreach (var (owner, state) in new[] { (SurveillanceCameraVisuals.Active, "camera"),
                                 (SurveillanceCameraVisuals.InUse, "camera_in_use"), (SurveillanceCameraVisuals.Disabled, "camera_off") })
                    {
                        appearance.SetData(uid, SurveillanceCameraVisualsKey.Key, owner);
                        appearance.OnChangeData(uid, sprite);
                        Assert.That(scene.HasColonyCameraLayer(uid, sprite), Is.True);
                        for (var turn = 0; turn < 4; turn++)
                        {
                            var model = catalog.WithDirection(match,turn*MathF.PI/2)!.Value.Model;
                            var elapsed = .01f;
                            var pose = model.SpriteStates[state];
                            for (var frame = 0; frame < pose.Frames.Count; frame++)
                            {
                                sprites.LayerSetAnimationTime((uid,sprite),SurveillanceCameraVisualsKey.Layer,elapsed);
                                Assert.That(scene.TrySpriteParts(sprite,model,out _,out var key), Is.True);
                                Assert.That(key, Is.EqualTo($"{state}:{frame}"));
                                elapsed += pose.Delays[frame];
                            }
                        }
                    }
                    sprites.LayerSetRsiState((uid,sprite),SurveillanceCameraVisualsKey.Layer,"camera_emp");
                    Assert.That(scene.HasColonyCameraLayer(uid,sprite), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }

    [TestCase("RMCSurveillanceCameraAlmayer")]
    [TestCase("CMUMohawkMidwayDropshipMidway1ed63c452c")]
    [TestCase("CMUMohawkOmahaNavyDropshipOmaha78b9d5179f")]
    public async Task CameraSwitchesBetweenSweepAndViewerDirections(string source)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var match = catalog.Resolve(source)!.Value;
                Assert.That(match.Exact, Is.True);
                foreach (var (state, directions) in new[] { ("camera",4), ("camera1",8) })
                {
                    sprites.LayerSetRsiState((uid,sprite),SurveillanceCameraVisualsKey.Layer,state);
                    var posed = scene.ShipCameraPose(catalog,match,uid,sprite);
                    var seen = new HashSet<int>();
                    for (var turn = 0; turn < directions; turn++)
                    {
                        var directed = catalog.WithDirection(posed,turn*MathF.Tau/directions)!.Value.Model;
                        Assert.That(directed.SourceSpriteOffset, Is.EqualTo(sprite.Offset));
                        if (source.StartsWith("CMUMohawk",StringComparison.Ordinal))
                            Assert.That(directed.GroundOffset, Is.EqualTo(new Vector2(0,.1f)));
                        Assert.That(directed.SourceDirections,Is.EqualTo(directions));
                        seen.Add(directed.ReferenceDirection!.Value);
                        var elapsed = .01f;
                        var pose = directed.SpriteStates[state];
                        for (var frame = 0; frame < pose.Frames.Count; frame++)
                        {
                            sprites.LayerSetAnimationTime((uid,sprite),SurveillanceCameraVisualsKey.Layer,elapsed);
                            Assert.That(scene.TrySpriteParts(sprite,directed,out _,out var key),Is.True);
                            Assert.That(key,Is.EqualTo($"{state}:{frame}"));
                            elapsed += pose.Delays[frame];
                        }
                    }
                    Assert.That(seen.Count,Is.EqualTo(directions));
                }
                sprites.LayerSetRsiState((uid,sprite),SurveillanceCameraVisualsKey.Layer,"cameraemp");
                Assert.That(scene.ShipCameraPose(catalog,match,uid,sprite),Is.Null);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
