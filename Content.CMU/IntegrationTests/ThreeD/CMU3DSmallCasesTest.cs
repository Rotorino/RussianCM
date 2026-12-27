using Content.Shared._RMC14.Inventory;
using Content.Shared._RMC14.Chemistry.ChemMaster;
using Content.Shared.Storage.Components;
using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSmallCasesTest : GameTest
{
    [Test]
    public async Task CasesFollowStorageAndItemSlotVisualizers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var appearance = Client.System<AppearanceSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ID.StartsWith("CMU3DMapSmallCase", StringComparison.Ordinal)).ToArray();
            Assert.That(models, Has.Length.EqualTo(5));
            foreach (var model in models)
            foreach (var owner in model.SourcePrototypes)
            {
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(catalog.Resolve(owner)!.Value.Model, Is.SameAs(model));
                    void Check(string expected)
                    {
                        appearance.OnChangeData(uid, sprite);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True, owner);
                        Assert.That(parts, Is.SameAs(model.SpriteStates[expected].Frames.Single().Parts));
                        Assert.That(key, Is.EqualTo(expected + ":0"));
                    }
                    if (owner == "CMPackFlare")
                    {
                        foreach (var fill in Enum.GetValues<CMItemSlotsVisuals>())
                        {
                            appearance.SetData(uid, CMItemSlotsLayers.Fill, fill);
                            Check(fill == CMItemSlotsVisuals.Empty ? "m94_e" : "m94");
                        }
                    }
                    else
                    {
                        foreach (var state in new[] { SharedBagState.Closed, SharedBagState.Open, SharedBagState.Closed })
                        {
                            appearance.SetData(uid, SharedBagOpenVisuals.BagState, state);
                            Check(state == SharedBagState.Open ? "open" : "closed");
                        }
                        appearance.SetData(uid, RMCPillBottleVisuals.Color, RMCPillBottleColors.Blue);
                        appearance.OnChangeData(uid, sprite);
                        Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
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
