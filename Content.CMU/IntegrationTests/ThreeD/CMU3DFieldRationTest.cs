using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Nutrition.EntitySystems;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DFieldRationTest : GameTest
{
    [Test]
    public async Task ServerOpeningSwitchesTheOriginalRationLayers()
    {
        var map = await Pair.CreateTestMap();
        var items = new List<(EntityUid Id, NetEntity Net, string Owner)>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                foreach (var owner in new[]
                         {
                             "RMCMREWeYa",
                             "RMCMREWeYaPMC",
                             "CMUMREFSR",
                             "AU14MREUPP",
                         })
                {
                    var id = SEntMan.SpawnAttachedTo(owner, map.GridCoords.Offset(new Vector2(3 * (items.Count % 3), 3 * (items.Count / 3))));
                    items.Add((id, SEntMan.GetNetEntity(id), owner));
                    Server.System<PvsOverrideSystem>().AddSessionOverride(id, ServerSession!);
                }
            });
            await CheckPose("closed");
            await Server.WaitAssertion(() =>
            {
                foreach (var item in items)
                    Server.System<OpenableSystem>().SetOpen(item.Id);
            });
            await CheckPose("open");
        }
        finally
        {
            await Server.WaitPost(() =>
            {
                foreach (var item in items)
                    SEntMan.DeleteEntity(item.Id);
            });
        }

        async Task CheckPose(string state)
        {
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
                    Assert.That(match.Model.ID, Is.EqualTo("CMU3DMapRation" + item.Owner));
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True, item.Owner);
                    Assert.That(parts, Is.SameAs(match.Model.SpriteStates[state].Frames.Single().Parts), item.Owner);
                    if (state == "open")
                    {
                        sprites.LayerSetVisible((uid, sprite), 0, false);
                        Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False, item.Owner);
                    }
                }
            });
        }
    }
}
