using System.IO;
using System.IO.Compression;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Packaging;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.ResourceManagement;
using Robust.Packaging.AssetProcessing;
using Robust.Packaging.AssetProcessing.Passes;
using Robust.Shared.ContentPack;
using Robust.Shared.Utility;
using SixLabors.ImageSharp;
using SixLabors.ImageSharp.PixelFormats;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPackagingTest : GameTest
{
    // Both the test prototypes and the mounted texture page survive a round reset.
    public override PoolSettings PoolSettings => new() { Connected = true, Fresh = true, Destructive = true };

    [Test]
    public async Task PackedModelNeedsNeitherLooseRsiStatesNorIndividualModelPngs()
    {
        const string state = "Textures/CMU14/Dropships/Mohawk/turf/mohawk_navy/walls.rsi/2,18.png";
        const string modelArt = "Textures/CMU14/ThreeD/test.png";
        const string path = "ThreeD/Prototypes/World/example.yml";
        const string yaml = """
            - type: cmu3DSurface
              id: CMUTestWall
              atlasIndex: 4827
              texture: /Textures/Test/Mohawk.rsi/2,18.png
            - type: cmu3DSurface
              id: CMUTestModelArt
              atlasIndex: 4608
              texture: /Textures/CMU14/ThreeD/test.png
            - type: cmu3DModel
              id: CMUTestHull
              label: Test hull
              parts:
              - label: Hull side
                min: -0.5, -0.5, 0
                max: 0.5, 0.5, 2
                color: '#12345678'
                surface: CMUTestWall
                surfaceAxis: YZ
                surfaceFlipU: true
                yaw: 90
              - label: Trim
                shape: CylinderZ
                min: 0, 0, 0
                max: 1, 1, 1
            """;

        using var bytes = new MemoryStream();
        await Client.WaitAssertion(() =>
        {
            using var stream = Client.ResolveDependency<IResourceCache>().ContentFileRead("/" + state);
            stream.CopyTo(bytes);
        });

        var incomplete = new CMU3DAssetPass();
        AssetGraph.CalculateGraph([incomplete]);
        incomplete.InjectFileFromText(path, yaml);
        incomplete.InjectFileFromMemory(modelArt, bytes.ToArray());
        var error = Assert.Throws<InvalidDataException>(incomplete.InjectFinished);
        Assert.That(error!.Message, Does.Contain("Mohawk.rsi/2,18.png"));

        using var output = new MemoryStream();
        using var zip = new ZipArchive(output, ZipArchiveMode.Update);
        var bake = new CMU3DAssetPass();
        var sink = new AssetPassZipWriter(zip);
        sink.AddDependency(bake);
        AssetGraph.CalculateGraph([bake, sink]);
        bake.InjectFileFromText(path, yaml);
        bake.InjectFileFromMemory("Textures/Test/Mohawk.rsi/2,18.png", bytes.ToArray());
        bake.InjectFileFromMemory(modelArt, bytes.ToArray());
        bake.InjectFinished();
        await sink.FinishedTask;

        Assert.That(zip.GetEntry(modelArt), Is.Null);
        Assert.That(zip.GetEntry("Textures/Test/Mohawk.rsi/2,18.png"), Is.Null);
        using var page = new MemoryStream();
        using (var stream = zip.GetEntry("ThreeD/Surfaces/18.bin")!.Open())
            stream.CopyTo(page);
        using var text = new StreamReader(zip.GetEntry(path)!.Open());
        var packed = text.ReadToEnd();
        Assert.That(packed, Does.Not.Contain("Hull side"));

        await Client.WaitAssertion(() =>
        {
            var changed = new Dictionary<Type, HashSet<string>>();
            CProtoMan.LoadString(packed, changed: changed);
            CProtoMan.ReloadPrototypes(changed);
            var parts = CProtoMan.Index<CMU3DModelPrototype>(changed[typeof(CMU3DModelPrototype)].Single()).Parts;
            Assert.That(parts, Has.Count.EqualTo(2));
            Assert.That(parts[0].Label, Is.EqualTo("Hull side"));
            Assert.That(parts[0].Surface?.Id, Is.EqualTo("CMUTestWall"));
            Assert.That(parts[0].SurfaceAxis, Is.EqualTo(CMU3DSurfaceAxis.YZ));
            Assert.That(parts[0].SurfaceFlipU, Is.True);
            Assert.That(parts[0].Yaw, Is.EqualTo(90));
            Assert.That(parts[0].Min, Is.EqualTo(new System.Numerics.Vector3(-.5f, -.5f, 0)));
            Assert.That(parts[0].Color, Is.EqualTo(Robust.Shared.Maths.Color.FromHex("#12345678")));
            Assert.That(parts[1].Shape, Is.EqualTo(CMU3DPartShape.CylinderZ));
            Assert.That(parts[1].Surface, Is.Null);
            Assert.That(parts[1].SurfaceAxis, Is.EqualTo(CMU3DSurfaceAxis.XZ));

            var resources = Client.ResolveDependency<IResourceCache>();
            var root = new MemoryContentRoot();
            root.AddOrUpdateFile(new ResPath("ThreeD/Surfaces/18.bin"), page.ToArray());
            resources.AddRoot(ResPath.Root, root);
            var surfaces = CMU3DSceneSurfaces.Load(CProtoMan, resources);
            using var source = Image.Load<Rgba32>(bytes.ToArray());
            var expected = new Rgba32[source.Width * source.Height];
            source.CopyPixelDataTo(expected);
            Assert.That(surfaces.ImageData(4827).Pixels, Is.EqualTo(expected));
            Assert.That(surfaces.ImageData(4608).Pixels, Is.EqualTo(expected));
            Assert.Throws<InvalidDataException>(() =>
                new CMU3DSceneSurfaces().ReadPage(new MemoryStream(page.ToArray()), [4827], new byte[4096]));
        });
    }
}
