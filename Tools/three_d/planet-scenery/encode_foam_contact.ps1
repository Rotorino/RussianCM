# Uses the compiled types and packing helpers from parse_native_shader.ps1.
param($fixture)
$atlas = [Activator]::CreateInstance($surfaceType)
foreach ($texture in $fixture.textures) {
    $bytes = [Convert]::FromBase64String($texture.rgba)
    $pixels = [Array]::CreateInstance($pixelType,$bytes.Length/4)
    for ($i=0; $i -lt $pixels.Length; $i++) {
        $j = 4*$i
        $pixels.SetValue($pixelConstructor.Invoke(@($bytes[$j],$bytes[$j+1],$bytes[$j+2],$bytes[$j+3])),$i)
    }
    $surfaceType.GetMethod('Add').Invoke($atlas,@([ushort]$texture.slot,[int]$texture.size[0],[int]$texture.size[1],$pixels)) | Out-Null
}
$secondCoat = @($fixture.parts | Select-Object -Skip $fixture.ashCount)
$parts = @($fixture.parts) + $secondCoat
$boxes = [Array]::CreateInstance($boxType,1+$parts.Count)
$uidType = [Nullable]::GetUnderlyingType($constructor.GetParameters()[4].ParameterType)
# Bright backing provides a measurable signal even under the darkest ash.
$boxes.SetValue($constructor.Invoke(@([System.Numerics.Vector3]::new(0,0,-.15),
    [System.Numerics.Vector3]::new(2,2,.1),[float]0,$white,$null,$boxShape,[ushort]0,$floorAxis,[float]1,$false)),0)
for ($i=0; $i -lt $parts.Count; $i++) {
    $p = $parts[$i]
    $owner = if ($i -lt $fixture.ashCount) { 6 } else { 13940 }
    $lift = 0
    if ($i -ge $fixture.parts.Count) {
        # A separate elevated copy is a control for two translucent owners.
        $owner = 20000
        $lift = 1
    }
    $source = [Activator]::CreateInstance($uidType,[object[]]@([int]$owner))
    $rgba = $p.color.TrimStart('#').PadRight(8,'F')
    $channels = @(foreach ($j in 0,2,4,6) { [float]([Convert]::ToByte($rgba.Substring($j,2),16)/255) })
    $color = $colorConstructor.Invoke($channels)
    $shape = [Enum]::Parse($constructor.GetParameters()[5].ParameterType,$p.shape)
    $axis = [Enum]::Parse($constructor.GetParameters()[7].ParameterType,$p.axis)
    $box = $constructor.Invoke(@([System.Numerics.Vector3]::new($p.center[0],$p.center[1],$p.center[2]+$lift),
        [System.Numerics.Vector3]::new($p.half[0],$p.half[1],$p.half[2]),[float]0,$color,$source,$shape,
        [ushort]$p.slot,$axis,[float]1,[bool]$p.flip))
    if ($owner -ne 6) {
        # Smooth-wall boxes receive crown decals through the live assembly.
        if ($p.shape -eq 'Box') { $boxType.GetProperty('WallCrown').SetValue($box,$true) }
        $flag = $boxType.GetProperty('FoamCoat')
        if ($flag) { $flag.SetValue($box,$true) }
    }
    $boxes.SetValue($box,1+$i)
}
$packed = [Activator]::CreateInstance($encodingType)
$encodingType.GetMethod('Build').Invoke($packed,@(,$boxes)) | Out-Null
if ($packed.AcceptedBoxes -ne $boxes.Count) { throw "Foam shader fixture omitted geometry" }
$gridWidth = $encodingType.GetField('GridTextureWidth').GetRawConstantValue()
$gridRows = $packed.GridPixels.Length/$gridWidth
@{
    ashCount=$fixture.ashCount;partCount=$fixture.parts.Count
    boxRows=$packed.BoxRows;gridWidth=$gridWidth;gridRows=$gridRows
    gridLayout=@($packed.SpatialSize,$packed.SpatialMin,$gridRows,$packed.BoxRows)
    gridZ=@($encodingType.GetField('SpatialZMin').GetRawConstantValue(),$packed.SpatialZStep,$packed.SpatialDepth)
    sceneZ=@($packed.MinZ,$packed.MaxZ);boxPixels=PackedPixels $packed.BoxPixels;gridPixels=PackedPixels $packed.GridPixels
    surfaceWidth=$atlas.Width;surfaceHeight=$atlas.Height;surfacePixels=PackedPixels $atlas.AtlasPixels()
    surfaceInformation=PackedPixels $atlas.Information
}
