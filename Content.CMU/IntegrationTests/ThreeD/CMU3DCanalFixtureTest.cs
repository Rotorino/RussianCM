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
public sealed class CMU3DCanalFixtureTest : GameTest
{
    [Test]
    public async Task CanalFixturesUseOriginalOffsetsAndFrames()
    {
        var map = await Pair.CreateTestMap();
        var items = new List<(EntityUid Id, NetEntity Net, string Owner)>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                foreach (var owner in new[]
                         {
                             "RMCPropPowerTransformer",
                             "RMCPropSlotmachineIdle",
                             "RMCPropSlotmachinebroken",
                         })
                {
                    var id = SEntMan.SpawnAttachedTo(owner, map.GridCoords.Offset(new Vector2(3 * items.Count, 0)));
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
                    var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DCanal" + item.Owner);
                    var match = catalog.Resolve(item.Owner)!.Value;
                    Assert.That(match.Exact, Is.True, item.Owner);
                    Assert.That(match.Model.ID, Is.EqualTo(model.ID), item.Owner);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Check(model.ReferenceState!);
                    var changed = item.Owner == "RMCPropPowerTransformer" ? "slotmachine_idle" : "transformer";
                    sprites.LayerSetRsiState((uid, sprite), 0, changed);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False, item.Owner);
                    sprites.LayerSetRsiState((uid, sprite), 0, model.ReferenceState!);
                    Check(model.ReferenceState!);
                    var expectedFrames = item.Owner == "RMCPropSlotmachineIdle" ? 6 : 1;
                    Assert.That(model.SpriteStates[model.ReferenceState!].Frames.Count(), Is.EqualTo(expectedFrames));

                    sprites.LayerSetVisible((uid, sprite), 0, false);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False, item.Owner);

                    void Check(string state)
                    {
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, item.Owner);
                        Assert.That(model.SpriteStates[state].Frames.Any(frame => ReferenceEquals(frame.Parts, parts)),
                            Is.True, item.Owner + " " + state);
                    }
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
