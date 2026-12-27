using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DServicePouchTest : GameTest
{
    [TestCase("RMCPouchChem", "Chemist")]
    [TestCase("RMCPouchConstructionFillLowGrade", "Construction")]
    [TestCase("RMCPouchDocumentSmall", "Document")]
    [TestCase("RMCPouchSyringeFill", "Syringe")]
    public async Task PouchFollowsClosedThenOpenLayers(string prototype, string variant)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var (used, open, state) in new[] { (0, false, "icon"), (1, false, "closed"),
                             (1, true, "open"), (0, true, "icon"), (1, false, "closed") })
                {
                    appearance.SetData(uid, StorageVisuals.StorageUsed, used);
                    appearance.SetData(uid, StorageVisuals.Open, open);
                    appearance.OnChangeData(uid, sprite);
                    var model = catalog.MedicBelt(match, sprite.BaseRSI?.Path.ToString())!.Value.Model;
                    Assert.That(model.ID, Is.EqualTo("CMU3DMapCarryBagPouch" + variant));
                    Assert.That(scene.TryMedicBelt(uid, sprite, model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames[0].Parts));
                }
                Client.System<SpriteSystem>().LayerSetVisible((uid, sprite), 2, true);
                Assert.That(scene.TryMedicBelt(uid, sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
