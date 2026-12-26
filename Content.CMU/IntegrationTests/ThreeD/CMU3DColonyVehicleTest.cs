using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DColonyVehicleTest : GameTest
{
    [Test]
    public async Task ColonyVehicleMatchesFourStockViews()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
            var catalog = new CMU3DSceneCatalog(models, _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var owners = models.Where(m => m.ID.StartsWith("CMU3DMapVehicle", StringComparison.Ordinal)).SelectMany(m => m.SourcePrototypes).ToArray();
            Assert.That(owners, Has.Length.EqualTo(76));
            Assert.That(owners.Count(o => o.StartsWith("RMCPropVehicleMonoSupron", StringComparison.Ordinal)), Is.EqualTo(44));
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
                        var frames = pose.SpriteStates[pose.ReferenceState!].Frames;
                        var animated = source == "RMCPropVehicleLoaderTruckBlackFilledF";
                        Assert.That(frames.Count, Is.EqualTo(animated ? 2 : 1), source);
                        Assert.That(frames.Any(frame => ReferenceEquals(frame.Parts, parts)), Is.True, source);
                        if (pose.ReferenceRsi == "_RMC14/Structures/Vehicles/vehicles3.rsi")
                        {
                            var dy = pose.ReferenceState switch
                            {
                                "small_truck_medical_f" or "armored_truck_blue_f" => 8f,
                                "box_van_mining" => 5f,
                                "armored_truck_wy_black_loaded_f" or "longtruck_wy_blue" => 4f,
                                _ => 0f
                            };
                            var pivot = Vector2.Transform(new Vector2(1.5f, dy / 32f), Matrix3x2.CreateRotation(yaw));
                            Assert.That(Vector2.Distance(CMU3DSceneLayout.GroundPivot(pose, yaw, sprite.NoRotation),
                                pivot), Is.LessThan(.0001f), source);
                        }
                        if (source.StartsWith("RMCPropVehicleMonoSupron", StringComparison.Ordinal))
                        {
                            Assert.That(pose.SourceDirections, Is.EqualTo(1));
                            var pivot = new Vector2(.5f, source.EndsWith("Offset", StringComparison.Ordinal) ? .3f :
                                pose.ReferenceState == "mizutani_orange_damage_f" ? 2.5f / 32f : 0f);
                            var rotated = Vector2.Transform(pivot, Matrix3x2.CreateRotation(yaw));
                            Assert.That(Vector2.Distance(CMU3DSceneLayout.GroundPivot(pose, yaw, sprite.NoRotation),
                                rotated), Is.LessThan(.0001f));
                        }
                        var direction = pose.SourceDirections == 4 ? new[] { 0, 2, 1, 3 }[turn] : 0;
                        Assert.That(pose.ReferenceDirection ?? 0, Is.EqualTo(direction), source);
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
