# Exercise the compiled client catalog without starting a client or locking build outputs.
param([Parameter(Mandatory)][string]$Fixture,[string]$DenseOutput)
$ErrorActionPreference = 'Stop'
$bin = (Resolve-Path (Join-Path $PSScriptRoot '../../../bin/Content.Client')).Path
$clientFile = if ($env:CMU_PLANET_CLIENT_DLL) { $env:CMU_PLANET_CLIENT_DLL } else { Join-Path $bin 'Content.Client.dll' }
function Read-Assembly($path) {
    $stream = [IO.MemoryStream]::new([IO.File]::ReadAllBytes($path))
    try { return [Runtime.Loader.AssemblyLoadContext]::Default.LoadFromStream($stream) }
    finally { $stream.Dispose() }
}
$resolve = [Func[Runtime.Loader.AssemblyLoadContext,Reflection.AssemblyName,Reflection.Assembly]] {
    param($context, $name)
    $path = if ($name.Name -eq 'Content.Shared' -and $env:CMU_PLANET_SHARED_DLL) { $env:CMU_PLANET_SHARED_DLL } else { Join-Path $bin ($name.Name + '.dll') }
    if (Test-Path -LiteralPath $path) { return Read-Assembly $path }
    return $null
}
[Runtime.Loader.AssemblyLoadContext]::Default.add_Resolving($resolve)
try {
    $data = Get-Content -Raw -LiteralPath $Fixture | ConvertFrom-Json -AsHashtable
    $client = Read-Assembly $clientFile
    $staticPrivate = [Reflection.BindingFlags]'Static,NonPublic'
    if ($data.vaseSeats) {
        $surface = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneSurface').GetConstructors()[0]
        $uid = [Activator]::CreateInstance($surface.GetParameters()[0].ParameterType,@([int]1))
        $seat = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DLiveSceneSystem').GetMethod('VaseSeat',$staticPrivate)
        foreach ($row in $data.vaseSeats) {
            $cap = $surface.Invoke(@($uid,[Numerics.Vector2]::Zero,[float]0,
                [Numerics.Vector3]::new($row.a[0],$row.a[1],0),[Numerics.Vector3]::new($row.b[0],$row.b[1],1)))
            $point = $seat.Invoke($null,@([Numerics.Vector2]::new($row.x,$row.y),
                [Numerics.Vector2]::new(-.09375,-.2075),[Numerics.Vector2]::new(.09375,$row.back),$cap))
            if ([Numerics.Vector2]::Distance($point,[Numerics.Vector2]::new($row.expected[0],$row.expected[1])) -gt .00001) {
                throw "Unexpected seat on $($row.host) at $point"
            }
        }
        Write-Output "$($data.vaseSeats.Count) saved and connected vase seats passed."
        return
    }
    if ($DenseOutput) {
        $control=$client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneControl',$true)
        $cameraType=$client.GetType('Content.Client.CMU14.ThreeD.CMU3DFirstPersonCamera',$true)
        $origin=[Numerics.Vector2]::new($data.origin[0],$data.origin[1])
        $camera=$cameraType.GetMethod('Frame').Invoke($null,@($origin,[float]0,[float]$data.pitch,
            [Numerics.Vector2]::new(1280,720),[float]75,[float]0))
        $bounds=$control.GetMethod('GridDecalPageBounds',$staticPrivate)
        $draw=$control.GetMethod('GridDecalDrawTransform',$staticPrivate)
        $pageTiles=$control.GetField('PageTiles',$staticPrivate).GetRawConstantValue()
        $layers=foreach ($row in $data.rows) {
            $size=[Numerics.Vector2]::new($row.size[0],$row.size[1])
            $center=[Numerics.Vector2]::new($row.xy[0],$row.xy[1])
            $point=[Numerics.Vector3]::new($center,[float].015)
            if (!$camera.IntersectsSphere($point, $size.Length()/2)) {continue}
            $angle=[float]$row.angle
            $range=$bounds.Invoke($null,@($center,$size,$angle))
            $pages=foreach ($x in $range.Item1.X..$range.Item2.X) {
                foreach ($y in $range.Item1.Y..$range.Item2.Y) {
                    $page=[Numerics.Vector2]::new(($x+.5)*$pageTiles,($y+.5)*$pageTiles)
                    $m=$draw.Invoke($null,@($center,$page,$angle,[Numerics.Vector2]::Zero))
                    @{x=$x;y=$y;matrix=@($m.M11,$m.M12,$m.M21,$m.M22,$m.M31,$m.M32)}
                }
            }
            @{index=$row.index; distance=[Numerics.Vector3]::DistanceSquared($point,$camera.Origin); pages=@($pages)}
        }
        @{layers=@($layers);actorLimit=$control.GetField('BillboardLimit',$staticPrivate).GetRawConstantValue();
          pageLimit=$control.GetField('DecalPageLimit',$staticPrivate).GetRawConstantValue();pageTiles=$pageTiles} |
            ConvertTo-Json -Depth 7 -Compress | Set-Content -LiteralPath $DenseOutput
        return
    }
    $compare = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneControl').GetMethod('CompareGridDecals',$staticPrivate)
    $stock = $client.GetType('Content.Client.Decals.Overlays.DecalOverlay').GetMethod('CompareDecalIndex',$staticPrivate)
    $planeCtor = $compare.GetParameters()[0].ParameterType.GetConstructors()[0]
    $planeParams = $planeCtor.GetParameters()
    function New-TestDecal($x,$y,$id,$z) {
        $indexCtor = $stock.GetParameters()[0].ParameterType.GetConstructors()[0]
        $chunk = [Activator]::CreateInstance($indexCtor.GetParameters()[0].ParameterType,@([int]$x,[int]$y))
        $index = $indexCtor.Invoke(@($chunk,[ushort]$id))
        return $planeCtor.Invoke(@($null,[Numerics.Vector2]::Zero,[Activator]::CreateInstance($planeParams[2].ParameterType),
                                   $false,[Activator]::CreateInstance($planeParams[4].ParameterType),[int]$z,$index))
    }
    $grass = New-TestDecal -2 6 1760 0
    foreach ($later in @((New-TestDecal -2 6 1775 0),(New-TestDecal -2 7 1 0),(New-TestDecal -1 0 1 0),(New-TestDecal -3 4 1 1))) {
        $expected = $grass.ZIndex.CompareTo($later.ZIndex)
        if (!$expected) { $expected = $stock.Invoke($null,@($grass.Index,$later.Index)) }
        if ($expected -ge 0 -or [Math]::Sign($compare.Invoke($null,@($grass,$later))) -ne [Math]::Sign($expected)) {
            throw 'First-person decal order differs from the stock overlay'
        }
    }
    Write-Output 'First-person decal comparison matches stock Z, chunk X/Y and saved ID order.'
    $catalogType = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneCatalog', $true)
    $ctor = $catalogType.GetConstructors()[0]
    $modelType = $ctor.GetParameters()[0].ParameterType.GenericTypeArguments[0]
    $models = [Array]::CreateInstance($modelType, $data.models.Count)
    for ($i = 0; $i -lt $models.Length; $i++) {
        $row = $data.models[$i]
        $model = [Activator]::CreateInstance($modelType)
        $modelType.GetProperty('ID').SetValue($model, $row.id)
        $model.SourcePrototypes = [string[]]$row.sourcePrototypes
        if ($null -ne $row.randomSpritePrototypes) {
            $model.RandomSpritePrototypes = [string[]]$row.randomSpritePrototypes
        }
        $model.RandomSpriteLayer = $row.randomSpriteLayer
        $model.ReferenceRsi = $row.referenceRsi
        if ($row.referencePrototype) { $model.ReferencePrototype = $row.referencePrototype }
        $model.ReferenceState = $row.referenceState
        $model.UseEntityRotation = [bool]$row.useEntityRotation
        $model.SourceSpriteRotates = [bool]$row.sourceSpriteRotates
        if ($row.groundOffset) { $model.GroundOffset = [Numerics.Vector2]::new($row.groundOffset[0],$row.groundOffset[1]) }
        if ($row.directionalModels) {
            $model.DirectionalModels = [string[]]$row.directionalModels
            $model.SourceDirections = $row.sourceDirections
            $model.ReferenceDirection = $row.referenceDirection
        }
        $models[$i] = $model
    }
    $parents = [Func[string,string[]]] { param($id) return ,([string[]]$data.parents[$id]) }
    $catalog = $ctor.Invoke(@($models,$parents))
    if ($data.pinnedPelts) {
        # The stock sort uses the projected bounds of the full RSI frame.
        $clyde=[Reflection.Assembly]::Load('Robust.Client').GetType('Robust.Client.Graphics.Clyde.Clyde',$true)
        $project=$clyde.GetMethod('TransformCenteredBox',$staticPrivate)
        $boxType=$project.GetParameters()[0].ParameterType.GetElementType()
        foreach ($size in 1,2) {
            $half=[float]($size/2)
            $box=$boxType::CenteredAround([Numerics.Vector2]::Zero,[Numerics.Vector2]::new($size,$size))
            $center=[Numerics.Vector2]::new(0,12.25)
            $bounds=$project.Invoke($null,@($box,[float]0,$center,[Numerics.Vector2]::new(32,-32)))
            if ($bounds.Top -ne 32*(-12.25+$half)) {throw "Unexpected Clyde screen sort height for $size tiles"}
        }
    }
    $poses=if ($data.spritePoses) { $data.spritePoses } elseif ($data.animatedLattice) { $data.animatedLattice } elseif ($data.pinnedPelts) { $data.models }
    foreach ($row in $poses) {
        $match=$catalog.Resolve($row.referencePrototype)
        if ($row.directionalModels) {
            $turns=if ($row.sourceDirections -eq 4) { @(0,2,1,3) } else { @(0,4,2,6,1,7,3,5) }
            $turn=$turns[$row.referenceDirection]
            $match=$catalog.WithDirection($match, [float]($turn * 2 * [Math]::PI/$row.sourceDirections))
        }
        $model=$match.Model
        if ($model.ID -cne $row.id) {throw "Pose admission selected the wrong model for $($row.id)"}
        $stateName=$model.ReferenceState
        $definition=$row.spriteStates[$stateName]
        $state=[Activator]::CreateInstance($model.SpriteStates.GetType().GenericTypeArguments[1])
        $model.SourceSpriteRotates=[bool]$row.sourceSpriteRotates
        $model.SourceDirections=$row.sourceDirections
        $model.SourcePinnedFacing=[bool]$row.sourcePinnedFacing
        if ($row.sourceSpriteOffset) {
            $model.SourceSpriteOffset=[Numerics.Vector2]::new($row.sourceSpriteOffset[0],$row.sourceSpriteOffset[1])
        }
        if ($model.SourcePinnedFacing) {
            $model.ReferenceDirection=$row.referenceDirection
            $model.ReferenceTint=$model.ReferenceTint.GetType()::FromHex($row.referenceTint)
        }
        foreach ($frame in $definition.frames) {
            $pose=[Activator]::CreateInstance($state.Frames.GetType().GenericTypeArguments[0])
            foreach ($p in $frame.parts) {
                $part=[Activator]::CreateInstance($pose.Parts.GetType().GenericTypeArguments[0])
                $part.Min=[Numerics.Vector3]::new($p.min[0],$p.min[1],$p.min[2])
                $part.Max=[Numerics.Vector3]::new($p.max[0],$p.max[1],$p.max[2])
                $part.Label=$p.label
                $pose.Parts.Add($part)
            }
            $state.Frames.Add($pose)
        }
        foreach ($delay in $definition.delays) {$state.Delays.Add([float]$delay)}
        $model.SpriteStates.Add($stateName,$state)
        $owner=$client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSpriteAppearance')
        $noRotation = if ($null -ne $row.sourceNoRot) { [bool]$row.sourceNoRot } else { $model.SourcePinnedFacing }
        if (!$owner.GetMethod('SupportsRotation').Invoke($null,@($model,$noRotation,$false,$false))) {throw "Rotation admission failed for $($model.ID)"}
        $select=$owner.GetMethod('TryParts')
        $layerType=$select.GetParameters()[1].ParameterType
        $white=$layerType.GetProperty('Color').PropertyType::White
        $color=if ($model.SourcePinnedFacing) {$model.ReferenceTint} else {$white}
        foreach ($i in 0..$state.Frames.Count) {
            $layer=[Activator]::CreateInstance($layerType,@($model.ReferenceRsi,$stateName,[int]$i,$true,$color,$true))
            $call=@($model,$layer,$model.SourceSpriteOffset,[Numerics.Vector2]::One,[float]0,$model.SourceDirections,$state.Frames.Count,$false,$null,$null)
            $ok=$select.Invoke($null,$call)
            if ($ok -ne ($i -lt $state.Frames.Count) -or ($ok -and ![Object]::ReferenceEquals($call[8],$state.Frames[$i].Parts))) {
                throw "Live frame selection failed for $($model.ID) at index $i"
            }
            if ($ok -and $data.potencyScale) {
                $call[3]=[Numerics.Vector2]::new($data.potencyScale,$data.potencyScale)
                if ($select.Invoke($null,$call)) {throw "Scaled produce incorrectly used unit-size geometry"}
            }
        }
    }
    if ($data.cornerMasks) {
        $method=$client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneLayout').GetMethod('CornerStates')
        foreach ($mask in $data.cornerMasks.Keys) {
            $states=$method.Invoke($null,@([int]$mask))
            if (($states -join ',') -ne ($data.cornerMasks[$mask] -join ',')) {
                throw "Compiled corner smoothing differs at neighbor mask $mask"
            }
        }
    }
    foreach ($id in $data.rotatingCarpets) {
        $match=$catalog.Resolve($id)
        $renderYaw=$client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneLayout').GetMethod('RenderYaw')
        foreach ($turn in 0,1,2,-1) {
            $yaw=[float]($turn*[Math]::PI/2)
            if (!$match.Exact -or $renderYaw.Invoke($null,@($match.Model,$yaw,$false,$false)) -ne $yaw) {
                throw "Incorrect carpet orientation for $id at $yaw"
            }
        }
    }
    foreach ($binding in $data.fixedCases) {
        $base = $catalog.Resolve($binding.id)
        if (!$base.Exact) { throw "Missing exact salvage model for $($binding.id)" }
        for ($turn=0;$turn -lt 8;$turn++) {
            $direction = $catalog.WithDirection($base,[float]($turn*[Math]::PI/4))
            if (!$binding.order[$turn] -and $null -eq $direction) { continue }
            if ($direction.Model.ID -cne $binding.order[$turn]) { throw "Wrong facing for $($binding.id)/$turn" }
        }
    }
    if ($data.staticModels) {
        if ($data.statueSeats -or $data.colossalBase) {
            $prototype = if ($data.colossalBase) {$data.colossalBase} else {'CMUHunterShipPlacedObjStructurePropHunterAncientTempleSmallStatueBaseColorableSmallStatueOffset0x4'}
            $base = $catalog.Resolve($prototype).Model
            $collect = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DScenePlacement').GetMethod('CollectSurfaces')
            $surfaces = [Activator]::CreateInstance($collect.GetParameters()[4].ParameterType)
            $base.SupportSurface = 'Central cap'
            $collect.Invoke($null,@($base,[Activator]::CreateInstance($collect.GetParameters()[1].ParameterType,@([int]1)),
                $base.GroundOffset,[float]0,$surfaces,$base.SpriteStates[$base.ReferenceState].Frames[0].Parts))
            if ($surfaces.Count -ne 1) {throw 'Missing pedestal cap'}
            $seat = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DLiveSceneSystem').GetMethod('StatueSeat',$staticPrivate)
            foreach ($model in $models) {
                if (!$model.ID.EndsWith('Offset0x22') -and !$model.ID.StartsWith('CMU3DPlanetColossalWarrior')) { continue }
                foreach ($part in $model.SpriteStates[$model.ReferenceState].Frames[0].Parts) { $model.Parts.Add($part) }
                $call = @($model,($model.GroundOffset-$surfaces[0].Position),$surfaces[0],[Numerics.Vector3]::Zero)
                $expectedY = if ($model.ID.EndsWith('SouthOffset0x22')) {-0.25} else {-0.15625}
                $expectedZ = .47075
                if ($data.colossalBase) { $expectedY = -.3437; $expectedZ = .4395 }
                if (!$seat.Invoke($null,$call) -or [Math]::Abs($call[3].Z - $expectedZ) -gt .00001 -or
                    [Math]::Abs($model.GroundOffset.Y + $call[3].Y - $expectedY) -gt .00001) {throw "Incorrect statue contact $($model.ID) $($call[3])"}
                if ($data.colossalBase) {
                    $boxType = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneBox')
                    $boxCtor = $boxType.GetConstructors()[0]
                    $params = $boxCtor.GetParameters()
                    $uid = [Activator]::CreateInstance($params[4].ParameterType.GenericTypeArguments[0],@([int]103694))
                    $encoder = [Activator]::CreateInstance($client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneEncoding'),@($true))
                    $boxes = [Array]::CreateInstance($boxType,$model.Parts.Count)
                    for ($i=0; $i -lt $boxes.Length; $i++) {
                        $p = $model.Parts[$i]
                        $boxes[$i] = $boxCtor.Invoke(@((($p.Min+$p.Max)/2+$call[3]),(($p.Max-$p.Min)/2),[float]0,
                            $p.Color,$uid,$p.Shape,[ushort]0,$params[7].DefaultValue,[float]1,$false))
                    }
                    $encoder.Build($boxes)
                    if ($encoder.AcceptedBoxes -ne $model.Parts.Count) { throw "Incomplete colossal statue $($model.ID)" }
                }
            }
        }
        if ($data.flowerLinen) {
            $sheet = $catalog.Resolve('CMBedsheetBrown').Model
            $mount = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneLayout').GetMethod('InsideWallParts')
            $encoder = [Activator]::CreateInstance($client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneEncoding'),@($true))
            $boxType = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DSceneBox')
            $boxCtor = $boxType.GetConstructors()[0]
            $bp = $boxCtor.GetParameters()
            $savedLight = [Activator]::CreateInstance($bp[4].ParameterType.GenericTypeArguments[0],@([int]27612))
            foreach ($entry in $data.wallTubeStates.GetEnumerator()) {
                $state = $entry.Value
                $inputParts = [Activator]::CreateInstance($sheet.Parts.GetType())
                foreach ($p in $state.parts) {
                    $part = [Activator]::CreateInstance($inputParts.GetType().GenericTypeArguments[0])
                    $part.Min = [Numerics.Vector3]::new($p.min[0],$p.min[1],$p.min[2])
                    $part.Max = [Numerics.Vector3]::new($p.max[0],$p.max[1],$p.max[2])
                    if ($p.shape) { $part.Shape = $p.shape }
                    $inputParts.Add($part)
                }
                $fitted = $mount.Invoke($null,@($inputParts,$true))
                foreach ($part in $fitted) {
                    if ($part.Max.Y -le -.5 -or $part.Max.Y -gt (-.5+1/512+.000001) -or
                        [math]::Round(1024*($part.Max.Y-$part.Min.Y)) -lt 1) {
                        throw "Wall tube leaves its room-facing relief $($part.Min) $($part.Max)"
                    }
                }
                foreach ($turn in 0..3) {
                    $yaw = [float]($turn*[Math]::PI/2)
                    $pose = $mount.Invoke($null,@($inputParts,($turn -ne 0 -and !($turn -eq 1 -and $entry.Key -eq 'ptube1'))))
                    $boxes = [Array]::CreateInstance($boxType,$pose.Count)
                    for ($i=0;$i -lt $pose.Count;$i++) {
                        $p = $pose[$i]
                        $center = ($p.Min+$p.Max)/2
                        $at = [Numerics.Vector3]::Transform($center,[Numerics.Matrix4x4]::CreateRotationZ($yaw))
                        $boxes[$i] = $boxCtor.Invoke(@($at,(($p.Max-$p.Min)/2),$yaw,$p.Color,$savedLight,$p.Shape,
                            [ushort]0,$bp[7].DefaultValue,[float]1,$false))
                    }
                    $encoder.Build($boxes)
                    if ($encoder.AcceptedBoxes -ne $pose.Count -or $encoder.OmittedBoxes) { throw 'Incomplete native wall-tube admission' }
                }
            }
            foreach ($p in $data.flowerLinen) {
                $part = [Activator]::CreateInstance($sheet.Parts.GetType().GenericTypeArguments[0])
                $part.Min = [Numerics.Vector3]::new($p.min[0], $p.min[1], $p.min[2])
                $part.Max = [Numerics.Vector3]::new($p.max[0], $p.max[1], $p.max[2])
                $part.Label = $p.label
                $sheet.Parts.Add($part)
            }
            $method = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DLiveSceneSystem').GetMethod('FoldedLinenHeight', $staticPrivate)
            $height = $method.Invoke($null, @($sheet, [float]0.479, [float]0.479))
            if ([Math]::Abs($height - .576) -gt .00001) { throw "Incorrect flower height on Solaris bedding $height" }
        }
        if ($data.trayOverlap) {
            $placement=$client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DScenePlacement')
            $collect=$placement.GetMethod('CollectSurfaces')
            $uidType=$collect.GetParameters()[1].ParameterType
            $surfaces=[Activator]::CreateInstance($collect.GetParameters()[4].ParameterType)
            foreach ($row in $data.models) {
                $model=$catalog.Resolve($row.sourcePrototypes[0]).Model
                $model.Placement=$row.placement
                $model.SupportSurface=$row.supportSurface
                $model.SupportProbePart=$row.supportProbePart
                foreach ($p in $row.parts) {
                    $part=[Activator]::CreateInstance($model.Parts.GetType().GenericTypeArguments[0])
                    $part.Min=[Numerics.Vector3]::new($p.min[0],$p.min[1],$p.min[2])
                    $part.Max=[Numerics.Vector3]::new($p.max[0],$p.max[1],$p.max[2])
                    $part.Label=$p.label
                    $model.Parts.Add($part)
                }
            }
            $position=[Numerics.Vector2]::new(188.5,-42.5)
            $tray=$catalog.Resolve('CMHydroponicsTray').Model
            $log=$catalog.Resolve('Log').Model
            $collect.Invoke($null,@($tray,[Activator]::CreateInstance($uidType,@([int]1625)),$position,[float]0,$surfaces,$null))
            $height=$placement.GetMethod('Offset').Invoke($null,@($log,[Activator]::CreateInstance($uidType,@([int]24442)),
                $position,$surfaces,[float]0,$true,$null))
            if ([Math]::Abs($height-.336) -gt .00001) {throw "Incorrect tower-cap elevation on Solaris tray: $height"}
            if ($data.crateOverlap) {
                $crate=$catalog.Resolve('RMCCrateConstruction').Model
                $surfaces.Clear()
                $open=[Activator]::CreateInstance($crate.Parts.GetType())
                foreach ($p in $data.crateOverlap) {
                    $part=[Activator]::CreateInstance($crate.Parts.GetType().GenericTypeArguments[0])
                    $part.Min=[Numerics.Vector3]::new($p.min[0],$p.min[1],$p.min[2])
                    $part.Max=[Numerics.Vector3]::new($p.max[0],$p.max[1],$p.max[2])
                    $part.Label=$p.label
                    $open.Add($part)
                }
                $position=[Numerics.Vector2]::new(160.5,55.5)
                $collect.Invoke($null,@($crate,[Activator]::CreateInstance($uidType,@([int]21167)),$position,[float]0,$surfaces,$open))
                $height=$placement.GetMethod('Offset').Invoke($null,@($log,[Activator]::CreateInstance($uidType,@([int]20663)),
                    $position,$surfaces,[float]0,$true,$null))
                if ([Math]::Abs($height-.4395) -gt .00001) {throw "Incorrect tower-cap elevation on Varadero crate: $height"}
            }
        }
        foreach ($row in $data.models) {
            foreach ($id in $row.sourcePrototypes) {
                $match = $catalog.Resolve($id)
                if (!$match.Exact -or $match.Model.ID -cne $row.id -or [string]$match.Model.ReferenceState -cne [string]$row.referenceState) {
                    throw "Incorrect exact model for $id"
                }
            }
        }
        Write-Output "$($models.Length) static source models passed compiled catalog resolution."
        return
    }
    foreach ($id in $data.fog) {
        if ($null -ne $catalog.Resolve($id)) { throw "Unexpected fog model for $id" }
    }
    $method = $catalogType.GetMethod('ResolveRandomSprite')
    $argsType = $method.GetParameters()[1].ParameterType.GenericTypeArguments
    $dictType = [Collections.Generic.Dictionary`2].MakeGenericType($argsType)
    $poses = 0
    foreach ($item in $data.trees) {
        $choice = [Activator]::CreateInstance($dictType)
        if (!$catalog.HasRandomSpriteVariants($item.id) -or $null -ne $catalog.ResolveRandomSprite($item.id,$choice)) {
            throw "Invalid unresolved pose for $($item.id)"
        }
        foreach ($state in $item.states) {
            $pair = [Activator]::CreateInstance($argsType[1], @($state,$null))
            $choice[$item.layer] = $pair
            $match = $catalog.ResolveRandomSprite($item.id,$choice)
            if (!$match.Exact -or $match.Model.ReferenceState -cne $state -or $match.Model.ReferenceRsi.TrimStart('/') -creplace '^Textures/','' -cne $item.rsi) {
                throw "Wrong live catalog result for $($item.id)/$state"
            }
            $poses++
        }
        $choice[$item.layer] = [Activator]::CreateInstance($argsType[1], @('unknown',$null))
        if ($null -ne $catalog.ResolveRandomSprite($item.id,$choice)) { throw "Unknown pose matched for $($item.id)" }
    }
    Write-Output "$poses source poses resolved through the compiled live catalog. Empty and unknown selections returned no model for all $($data.trees.Count) randomized scenery prototypes. All $($data.fog.Count) fog prototypes returned no model."
    $owner = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DOutdoorAppearance', $true)
    $admit = $owner.GetMethod('Resolve')
    $spriteType = $admit.GetParameters()[1].ParameterType
    $flags = [Reflection.BindingFlags]'Instance,Public,NonPublic'
    function New-SourceSprite($rsi, $state) {
        $sprite = [Activator]::CreateInstance($spriteType)
        $base = $spriteType.GetField('_baseRsi', $flags)
        $rsiCtor = $base.FieldType.GetConstructors()[0]
        $types = $rsiCtor.GetParameters()
        $size = [Activator]::CreateInstance($types[0].ParameterType, @(32,32))
        $path = [Activator]::CreateInstance($types[1].ParameterType, @("/Textures/$rsi"))
        $base.SetValue($sprite, $rsiCtor.Invoke(@($size,$path,0)))
        $layers = $spriteType.GetField('Layers',$flags).GetValue($sprite)
        $layerType = $layers.GetType().GenericTypeArguments[0]
        $layer = [Activator]::CreateInstance($layerType, @($sprite))
        $field = $layerType.GetField('StateId',$flags)
        $field.SetValue($layer,[Activator]::CreateInstance($field.FieldType,@($state)))
        [void]$layers.GetType().GetMethod('Add').Invoke($layers,@($layer))
        return ,$sprite
    }
    $live = $client.GetType('Content.Client.CMU14.ThreeD.Scene.CMU3DLiveSceneSystem')
    $system = [Runtime.CompilerServices.RuntimeHelpers]::GetUninitializedObject($live)
    if ($data.graves) {
        . (Join-Path $PSScriptRoot 'check_burial_graves.ps1')
        return
    }
    $offsetMethod = $live.GetMethod('TryPlacedMaterialOffset',$flags)
    if ($data.graveCrossOffset) {
        $cross=$catalog.Resolve('RMCGraveCross')
        if (!$cross.Exact) {throw 'Grave cross lacks an exact source model'}
        $cross.Model.SourceSpriteRotates=[bool]$data.graveCrossOffset.sourceSpriteRotates
        $cross.Model.SourceDirections=[int]$data.graveCrossOffset.sourceDirections
        $sprite=New-SourceSprite $cross.Model.ReferenceRsi $cross.Model.ReferenceState
        $source=[Numerics.Vector2]::new(-.3125,-.125)
        $spriteType.GetField('offset',$flags).SetValue($sprite,$source)
        foreach ($yaw in 0,([math]::PI/2)) {
            $args2=@([Activator]::CreateInstance($offsetMethod.GetParameters()[0].ParameterType),$sprite,$cross.Model,
                [float]$yaw,[Numerics.Vector2]::Zero)
            $expected=if (!$yaw) {$source} else {[Numerics.Vector2]::new(.125,-.3125)}
            if (!$offsetMethod.Invoke($system,$args2) -or [Numerics.Vector2]::Distance($args2[4],$expected) -gt .00001) {
                throw 'Grave cross lost its saved sprite offset'
            }
        }
    }
    $vase = [Activator]::CreateInstance($modelType)
    $modelType.GetProperty('ID').SetValue($vase,'CMU3DPlanetFlowerVase')
    $vase.Placement='surface'
    $vase.SourceSpriteRotates=$true
    $vase.UseEntityRotation=$true
    $vase.SourceDirections=1
    $vase.ReferenceRsi='_RMC14/Objects/Misc/flower_vase.rsi'
    foreach ($proto in 'RMCFlowerVase','RMCFlowerVaseBlue') {
        $vase.ReferencePrototype=$proto
        $sprite=New-SourceSprite $vase.ReferenceRsi 'bluewhiteflowers'
        $spriteType.GetField('offset',$flags).SetValue($sprite,[Numerics.Vector2]::new(-.21875,1))
        $call=@([Activator]::CreateInstance($offsetMethod.GetParameters()[0].ParameterType),$sprite,$vase,
                [float]([math]::PI/2),[Numerics.Vector2]::Zero)
        if (!$offsetMethod.Invoke($system,$call) -or [Numerics.Vector2]::Distance($call[4],[Numerics.Vector2]::new(-1,-.21875)) -gt .00001) {
            throw "Saved offset rotation failed for $proto"
        }
    }
    foreach ($row in $data.sourceCases) {
        $sprite = New-SourceSprite $row.rsi $row.state
        if ($row.layerRsi) {
            $base=$spriteType.GetField('_baseRsi',$flags)
            $layers=$spriteType.GetField('Layers',$flags).GetValue($sprite)
            $layers.GetType().GenericTypeArguments[0].GetField('_rsi',$flags).SetValue($layers[0],$base.GetValue($sprite))
            $base.SetValue($sprite,$null)
        }
        if ($row.expected -in 'Glowshroom','HunterGlow') {
            $layers = $spriteType.GetField('Layers',$flags).GetValue($sprite)
            $shader = $layers.GetType().GenericTypeArguments[0].GetField('ShaderPrototype',$flags)
            $shader.SetValue($layers[0],[Activator]::CreateInstance([Nullable]::GetUnderlyingType($shader.FieldType),@('unshaded')))
        }
        $result = $admit.Invoke($null, @($row.id,$sprite))
        if ($result.ToString() -ne $row.expected) { throw "Unexpected outdoor admission for $($row.id): $result" }
        $visible = $owner.GetMethod('SpriteVisible')
        if (!$visible.Invoke($null,@($sprite))) { throw "Visible source omitted for $($row.id)" }
        $field = $spriteType.GetField('color',$flags)
        $original = $field.GetValue($sprite)
        $field.SetValue($sprite,$original.WithAlpha([float]0))
        if ($visible.Invoke($null,@($sprite))) { throw "Transparent source admitted for $($row.id)" }
        $field.SetValue($sprite,$original.WithAlpha([float]0.3))
        if (!$visible.Invoke($null,@($sprite))) { throw "Fading source omitted for $($row.id)" }
        $spriteType.GetField('_visible',$flags).SetValue($sprite,$false)
        if ($visible.Invoke($null,@($sprite))) { throw "Hidden source admitted for $($row.id)" }
    }
    foreach ($item in $data.trees) {
        foreach ($state in $item.states) {
            $selected = [Activator]::CreateInstance($dictType)
            $selected[$item.layer] = [Activator]::CreateInstance($argsType[1], @($state,$null))
            $match = $catalog.ResolveRandomSprite($item.id,$selected)
            $sprite = New-SourceSprite $item.rsi $state
            if (!$owner.GetMethod('RandomSceneryMatches').Invoke($null,@($item.id,$sprite,$match.Model))) {
                throw "Live layer did not match $($item.id)/$state"
            }
            $layers = $spriteType.GetField('Layers',$flags).GetValue($sprite)
            $color = $layers.GetType().GenericTypeArguments[0].GetProperty('Color')
            $color.SetValue($layers[0],$color.GetValue($layers[0]).WithAlpha([float]0.35))
            if ($owner.GetMethod('RandomSceneryMatches').Invoke($null,@($item.id,$sprite,$match.Model))) {
                throw "Layer fade did not return to the source sprite for $($item.id)/$state"
            }
            if ($item.id -in 'SalvageSpawnerBookpile','SalvageSpawnerFoodstuff','SalvageSpawnerGlassBottles','SalvageSpawnerTrashbags' -and
                $owner.GetMethod('ResolveBillboard').Invoke($null,@($item.id,$sprite)).ToString() -ne 'GroundEffect') {
                throw "Fading $($item.id)/$state lost its floor sprite"
            }
        }
    }
    Write-Output "$($data.sourceCases.Count) first-person appearance cases passed through the compiled admission method."
} finally {
    [Runtime.Loader.AssemblyLoadContext]::Default.remove_Resolving($resolve)
}
