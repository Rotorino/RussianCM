using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using static Content.Shared.Paper.PaperComponent;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DLetterheadTest : GameTest
{
    [TestCase("CMUPaperUN", "paper", "paper_faction_words")]
    [TestCase("CMUPaperCream", "paper", "paper_words")]
    [TestCase("CMUResearchGrant", "paper_wy", "paper_wy_grant")]
    public async Task WritingAndStampFollowLivePaperLayers(string prototype, string blank, string written)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var appearance = Client.System<AppearanceSystem>();

                foreach (var status in new[] { PaperStatus.Blank, PaperStatus.Written, PaperStatus.Blank })
                {
                    appearance.SetData(uid, PaperVisuals.Status, status);
                    appearance.OnChangeData(uid, sprite);
                    var state = status == PaperStatus.Written ? written : blank;
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(match.Model.SpriteStates[state].Frames[0].Parts));
                }

                appearance.SetData(uid, PaperVisuals.Stamp, "paper_stamp-approve");
                appearance.OnChangeData(uid, sprite);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
                appearance.SetData(uid, PaperVisuals.Stamp, string.Empty);
                appearance.OnChangeData(uid, sprite);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.True);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
