using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DLooseSheetTest : GameTest
{
    [TestCase("CMSheetGlass1", "glass")]
    [TestCase("CMSheetGlass25", "glass_3")]
    [TestCase("CMSheetGlass30", "glass_3")]
    [TestCase("SheetClockworkGlass", "cglass_3")]
    [TestCase("SheetGlass", "glass_3")]
    [TestCase("SheetPGlass", "pglass_3")]
    [TestCase("SheetPaper", "paper_3")]
    [TestCase("SheetPlasma", "plasma_3")]
    [TestCase("SheetPlasma10", "plasma_2")]
    [TestCase("SheetPlastic", "plastic_3")]
    [TestCase("SheetRGlass", "rglass_3")]
    [TestCase("SheetRPGlass", "rpglass_3")]
    [TestCase("SheetRUGlass", "ruglass_3")]
    [TestCase("SheetUGlass", "uglass_3")]
    [TestCase("SheetUranium", "uranium_3")]
    [TestCase("SheetUranium1", "uranium")]
    public async Task LooseSheetsFollowInitializedLayer(string prototype, string authored)
    {
        var map = await Pair.CreateTestMap();
        EntityUid uid = default;
        NetEntity net = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                uid = SEntMan.SpawnAttachedTo(prototype, map.GridCoords);
                net = SEntMan.GetNetEntity(uid);
                Server.System<PvsOverrideSystem>().AddSessionOverride(uid, ServerSession!);
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapSheetGlass" + prototype);
                var sprite = CEntMan.GetComponent<SpriteComponent>(CEntMan.GetEntity(net));
                var state = sprite.AllLayers.Single(layer => layer.Visible).RsiState.Name!;
                TestContext.Out.WriteLine($"{prototype} initialized as {state}");
                Assert.That(state, Is.EqualTo(authored));
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames.Single().Parts));
            });
        }
        finally
        {
            if (uid.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(uid));
        }
    }
}
