using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DGasMinerTest : GameTest
{
    [TestCase("CMUGasMinerNitrogenPortable", "CMU3DShipPortableMiner")]
    [TestCase("CMUGasMinerOxygenPortable", "CMU3DShipPortableMiner")]
    [TestCase("GasMinerAmmonia", "CMU3DMapGasMiner")]
    [TestCase("GasMinerCarbonDioxide", "CMU3DMapGasMiner")]
    [TestCase("GasMinerFrezon", "CMU3DMapGasMiner")]
    [TestCase("GasMinerNitrogenStationLarge", "CMU3DMapGasMiner")]
    [TestCase("GasMinerNitrousOxide", "CMU3DMapGasMiner")]
    [TestCase("GasMinerOxygenStationLarge", "CMU3DMapGasMiner")]
    [TestCase("GasMinerPlasma", "CMU3DMapGasMiner")]
    [TestCase("GasMinerTritium", "CMU3DMapGasMiner")]
    [TestCase("GasMinerWaterVapor", "CMU3DMapGasMiner")]
    public async Task StationAndPortableUseMinerState(string prototype, string modelId)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(model.SpriteStates["miner"].Frames[0].Parts));
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
