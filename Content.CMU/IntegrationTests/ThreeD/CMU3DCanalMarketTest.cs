using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCanalMarketTest : GameTest
{
    [Test]
    public async Task CanalMarketUsesSavedFacingsAndOriginalPoses()
    {
        var map = await Pair.CreateTestMap();
        var items = new List<(EntityUid Id, NetEntity Net, string Owner)>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                foreach (var owner in new[]
                         {
                             "RMCPropFactoryRoboticArm",
                             "RMCPropFactoryRoboticArm2",
                             "RMCPropSupermartBasketApples",
                             "RMCPropSupermartFreezerLeft",
                             "RMCPropSupermartFreezerRight",
                             "RMCPropSupermartShelf1",
                             "RMCPropSupermartShelf2",
                             "RMCPropSupermartShelfEmpty",
                             "RMCPropSupermartSodaRack",
                         })
                {
                    var id = SEntMan.SpawnAttachedTo(owner, map.GridCoords.Offset(new Vector2(3 * (items.Count % 3), 3 * (items.Count / 3))));
                    items.Add((id, SEntMan.GetNetEntity(id), owner));
                    Server.System<PvsOverrideSystem>().AddSessionOverride(id, ServerSession!);
                }
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprites = Client.System<SpriteSystem>();
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray(), _ => null);
                foreach (var item in items)
                {
                    var uid = CEntMan.GetEntity(item.Net);

                    var match = catalog.Resolve(item.Owner)!.Value;
                    Assert.That(match.Exact, Is.True, item.Owner);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var single = item.Owner is "RMCPropSupermartBasketApples" or "RMCPropSupermartShelfEmpty"
                        or "RMCPropSupermartSodaRack";
                    var expected = "CMU3DCanal" + item.Owner;
                    Assert.That(match.Model.ID, Is.EqualTo(single ? expected : expected + "South"));
                    if (item.Owner == "RMCPropSupermartShelfEmpty")
                    {
                        Assert.That(match.Model.SupportSurface, Is.EqualTo("Stock shelf"));
                        continue;
                    }

                    var facings = new[] { "South", "East", "North", "West" };
                    for (var turn = 0; turn < (single ? 1 : 4); turn++)
                    {
                        var model = catalog.WithDirection(match, turn * MathF.PI / 2)!.Value.Model;
                        Assert.That(model.ID, Is.EqualTo(single ? expected : expected + facings[turn]));
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, item.Owner);
                        var frames = model.SpriteStates[model.ReferenceState!].Frames;
                        var moving = item.Owner is "RMCPropFactoryRoboticArm" or "RMCPropFactoryRoboticArm2";
                        Assert.That(frames.Count(), Is.EqualTo(moving ? 2 : 1));
                        Assert.That(frames.Any(frame => ReferenceEquals(frame.Parts, parts)), Is.True, model.ID);
                    }

                    sprites.LayerSetVisible((uid, sprite), 0, false);
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False, item.Owner);
                }
            });
        }
        finally
        {
            await Server.WaitPost(() =>
            {
                foreach (var item in items)
                    SEntMan.DeleteEntity(item.Id);
            });
        }
    }
}
