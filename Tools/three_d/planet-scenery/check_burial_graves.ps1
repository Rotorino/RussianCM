# Exercise the actual two-layer storage admission on headless sprite instances.
$spriteSystemField = $live.GetField('_sprites',$flags)
$spriteSystemField.SetValue($system,[Runtime.CompilerServices.RuntimeHelpers]::GetUninitializedObject($spriteSystemField.FieldType))
$method = $live.GetMethod('TryWoodenCabinet',$flags)
$uid = [Activator]::CreateInstance($method.GetParameters()[0].ParameterType)
$doorKey = [Enum]::Parse($client.GetType('Content.Client.Storage.Visualizers.StorageVisualLayers'), 'Door')
foreach ($row in $data.models) {
    $match = $catalog.Resolve($row.referencePrototype)
    if (!$match.Exact) {throw "Missing grave binding $($row.id)"}
    $model = $match.Model
    $model.SourceDirections = 1
    foreach ($name in 'closed','open') {
        $pose = [Activator]::CreateInstance($model.SpriteStates.GetType().GenericTypeArguments[1])
        $frame = [Activator]::CreateInstance($pose.Frames.GetType().GenericTypeArguments[0])
        foreach ($p in $row.spriteStates[$name].frames[0].parts) {
            $part = [Activator]::CreateInstance($frame.Parts.GetType().GenericTypeArguments[0])
            $part.Min = [Numerics.Vector3]::new($p.min[0],$p.min[1],$p.min[2])
            $part.Max = [Numerics.Vector3]::new($p.max[0],$p.max[1],$p.max[2])
            $frame.Parts.Add($part)
        }
        $pose.Delays.Add([float]1)
        $pose.Frames.Add($frame)
        $model.SpriteStates.Add($name,$pose)

        $sprite = New-SourceSprite $row.referenceRsi 'base'
        $sprite.NoRotation = $true
        $layers = $spriteType.GetField('Layers',$flags).GetValue($sprite)
        $layerType = $layers.GetType().GenericTypeArguments[0]
        foreach ($i in 1,2) {
            $layer = [Activator]::CreateInstance($layerType,@($sprite))
            $layerType.GetField('Index',$flags).SetValue($layer,$i)
            $layers.GetType().GetMethod('Add').Invoke($layers,@($layer))
        }
        $spriteType.GetProperty('LayerMap',$flags).GetValue($sprite).Add($doorKey,1)
        $rsi = $spriteType.GetField('_baseRsi',$flags).GetValue($sprite)
        $field = $layerType.GetField('_actualState',$flags)
        $ctor = $field.FieldType.GetConstructors($flags)[0]
        $cp = $ctor.GetParameters()
        $icons = [Array]::CreateInstance($cp[5].ParameterType.GetElementType(),0)
        foreach ($i in 0,1) {
            $state = if ($i) {$name} else {'base'}
            $stateId = [Activator]::CreateInstance($cp[2].ParameterType,@($state))
            $layerType.GetField('StateId',$flags).SetValue($layers[$i],$stateId)
            $field.SetValue($layers[$i],$ctor.Invoke(@($rsi.Size,$rsi,$stateId,[Enum]::Parse($cp[3].ParameterType,'Dir1'),[float[]]@(1),$icons)))
        }
        foreach ($labelled in $false,$true) {
            $layerType.GetField('_visible',$flags).SetValue($layers[2],$labelled)
            $call = @($uid,$sprite,$model,$null,$null)
            $ok = $method.Invoke($system,$call)
            if ($ok -eq $labelled -or ($ok -and ($call[4] -cne "${name}:0" -or ![Object]::ReferenceEquals($call[3],$frame.Parts)))) {
                throw "Grave admission differed for $($row.id)/$name with label $labelled"
            }
        }
    }
}
Write-Output "$($data.models.Count) grave models passed native open/closed layer selection and visible paper fallback."
