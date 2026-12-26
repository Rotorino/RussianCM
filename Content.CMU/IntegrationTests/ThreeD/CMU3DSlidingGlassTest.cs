using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Doors.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSlidingGlassTest : GameTest
{
    [Test]
    public async Task GlassDoorUsesLiveFacingAndFrame()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var match = catalog.Resolve("CMWindoor")!.Value;
            Assert.That(match.Exact, Is.True);
            Assert.That(match.Model.ID, Is.EqualTo("CMU3DWindoor"));
            var uid = CEntMan.Spawn("CMWindoor", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var door = CEntMan.GetComponent<DoorComponent>(uid);
                Assert.That(sprites.LayerMapTryGet((uid, sprite), DoorVisualLayers.Base, out var basis, false), Is.True);
                var directions = new[] { Direction.South, Direction.North, Direction.East, Direction.West };
                for (var i = 0; i < directions.Length; i++)
                {
                    Client.System<SharedTransformSystem>().SetLocalRotation(uid, directions[i].ToAngle());
                    foreach (var (pose, name) in new[]
                    {
                        (DoorState.Closed, door.ClosedSpriteState),
                        (DoorState.Opening, door.OpeningSpriteState),
                        (DoorState.Open, door.OpenSpriteState),
                        (DoorState.Closing, door.ClosingSpriteState),
                    })
                    {
                        var model = catalog.WithDoorState(match, pose)!.Value.Model;
                        Assert.That(model.ID, Is.EqualTo(match.Model.ID));
                        sprites.LayerSetRsiState((uid, sprite), basis, name);
                        var id = i == 0 ? name : $"{model.ReferenceRsi}/{i}/{name}";
                        var animation = model.AirlockLayers[id];
                        var count = pose is DoorState.Closed or DoorState.Open ? 1 : 7;
                        Assert.That(animation.Frames.Count, Is.EqualTo(count));
                        var time = .001f;
                        for (var frame = 0; frame < count; frame++)
                        {
                            sprites.LayerSetAnimationTime((uid, sprite), basis, time);
                            var label = $"{directions[i]} {pose} frame {frame}";
                            Assert.That(scene.TryLayeredAirlock(uid, sprite, model, out var parts), Is.True, label);
                            var expected = animation.Frames[frame].Parts;
                            var leaf = parts!.Take(expected.Count).ToArray();
                            Assert.That(leaf.Select(p => p.Surface), Is.EqualTo(expected.Select(p => p.Surface)), label);
                            Assert.That(leaf.Min(p => p.Min.Y), Is.GreaterThanOrEqualTo(-.49001f), label);
                            Assert.That(leaf.Max(p => p.Max.Y), Is.LessThanOrEqualTo(-.35999f), label);
                            var width = leaf.Max(p => p.Max.X) - leaf.Min(p => p.Min.X);
                            if (pose == DoorState.Open)
                                Assert.That(width, Is.EqualTo((i < 2 ? 13 : 18) / 32f).Within(.0001f), label);
                            if (pose == DoorState.Closed)
                                Assert.That(width, Is.EqualTo(1f).Within(.0001f), label);
                            time += animation.Delays[frame];
                        }
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
