using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Power;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DAIEquipmentTest : GameTest
{
    [Test]
    public async Task LivePowerLayerSelectsTheAuthoredComposition()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(models, _ => null);
            foreach (var source in new[] { "RMCAICoreProcessor", "MUTHURAICoreProcessor", "RMCAICoreProcessorBioscan", "RMCAICoreProcessorInterface", "RMCAICoreProcessorHERMES", "RMCAICoreSubstrate", "AU14AICoreSubstrateMUTHUR", "RMCAICoreCPU", "AU14AICoreCPUMUTHUR", "RMCWhiteSensorComputer" })
            {
                var item = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var model = catalog.Resolve(source)!.Value.Model;
                    var sprite = CEntMan.GetComponent<SpriteComponent>(item);
                    var overlay = CMU3DLiveSceneSystem.TelecomOverlay(model.ID)!;
                    foreach (var active in new[] { false, true })
                    {
                        sprites.LayerSetVisible((item, sprite), PowerDeviceVisualLayers.Powered, active);
                        var state = active ? overlay : model.ReferenceState!;
                        var pose = model.SpriteStates[state];
                        for (var frame = 0; frame < pose.Frames.Count; frame++)
                        {
                            if (active)
                                sprites.LayerSetAnimationTime((item, sprite), 1, pose.Delays.Take(frame).Sum() + .001f);
                            Assert.That(scene.TryTelecomParts(item, sprite, model, overlay, out var parts, out _), Is.True);
                            Assert.That(parts, Is.SameAs(pose.Frames[frame].Parts));
                        }
                    }
                    sprites.LayerSetColor((item, sprite), PowerDeviceVisualLayers.Powered, Color.Red);
                    Assert.That(scene.TryTelecomParts(item, sprite, model, overlay, out _, out _), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(item);
                }
            }
        });
    }

    [Test]
    public async Task ConsoleMatchesFourStockViews()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(models, _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var owners = new[] { "RMCAIConsoleARES", "RMCAIConsoleHERMES" };
            foreach (var source in owners)
            {
                var uid = CEntMan.Spawn(source, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var layer = sprite.AllLayers.Single(l => l.Visible);
                    foreach (var turn in new[] { 0, 1, 2, 3 })
                    {
                        var yaw = turn * MathF.PI / 2;
                        var match = catalog.WithDirection(catalog.Resolve(source), yaw);
                        Assert.That(match?.Exact, Is.True, source);
                        var pose = match!.Value.Model;
                        Assert.That(pose.SourceSpriteOffset, Is.EqualTo(sprite.Offset), source);
                        Assert.That(pose.ReferenceState, Is.EqualTo(layer.RsiState.Name), source);
                        Assert.That(scene.TrySpriteParts(sprite, pose, out var parts, out _), Is.True, source);
                        Assert.That(parts, Is.SameAs(pose.SpriteStates[pose.ReferenceState!].Frames.Single().Parts));
                        var direction = pose.SourceDirections == 4 ? new[] { 0, 2, 1, 3 }[turn] : 0;
                        Assert.That(pose.ReferenceDirection ?? 0, Is.EqualTo(direction), source);
                        var target = turn == 3 ? "CMWallReinforcedHeavyAlmayerAI" : "CMWallMetalAlmayer";
                        var wall = catalog.Resolve(target)!.Value.Model;
                        var rear = new Vector2(-MathF.Sin(yaw), MathF.Cos(yaw));
                        var neighbor = new CMU3DSceneRearWall(wall.Parts, 0, rear * .55f);
                        Assert.That(CMU3DScenePlacement.TryRearWallOffset(pose, uid, Vector2.Zero, 0,
                            [], [neighbor], out var fit), Is.True);
                        var shift = new Vector2(fit.X, fit.Y);
                        Assert.That(Vector2.Dot(shift, rear), Is.LessThan(-.05f));
                        Assert.That(Vector2.Dot(shift, new Vector2(rear.Y, -rear.X)), Is.EqualTo(0).Within(.00001f));
                    }
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}
