using static Content.Shared.CMU14.TacticalMap.Reconstruction.CMUReconFurniture;

namespace Content.IntegrationTests.CMU14.TacticalMap;

[TestFixture]
public sealed class CMUReconFurnitureTest
{
    [Test]
    public void TexturePreservesDimensionsInCentimetres()
    {
        var pixels = EncodeTexture();
        Assert.That(pixels.Length, Is.EqualTo(TextureWidth * TextureHeight * 4));
        var models = 0;
        for (var row = 0; row < TextureHeight; row++)
        {
            if (!TryGet((byte) (FirstMaterial + row), out var model))
                continue;
            models++;
            var offset = row * TextureWidth * 4;
            Assert.That(pixels[offset], Is.EqualTo((int) MathF.Round(model.Height * 100)));
            Assert.That(pixels[offset + 3], Is.EqualTo(model.Parts.Length));
            offset += 4;
            foreach (var part in model.Parts)
            {
                foreach (var corner in new[] { part.Min, part.Max })
                {
                    Assert.That(pixels[offset], Is.EqualTo((int) MathF.Round(corner.X * 100)));
                    Assert.That(pixels[offset + 1], Is.EqualTo((int) MathF.Round(corner.Y * 100)));
                    Assert.That(pixels[offset + 2], Is.EqualTo((int) MathF.Round(corner.Z * 100)));
                    offset += 4;
                }
            }
        }
        Assert.That(models, Is.GreaterThan(0));
    }
}
