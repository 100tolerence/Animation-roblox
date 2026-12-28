-- ♡ Cute Float Kick ♡ : à coller dans la Command Bar de Roblox Studio.
-- Crée le CurveAnimation (boucle de 4 s, R15) dans ServerStorage.
local DUREE, PAS = 4, 0.1
local sin = math.sin

-- angles en degrés {x, y, z}, mêmes valeurs que l'aperçu web
local function pose(t)
	local w = 2 * math.pi * t / DUREE
	local a, b = sin(w), sin(2 * w)
	local haut, bas = {-54 + 3 * b, 0, -13}, {-67, 0, -30}
	local function miroir(v) return {v[1], -v[2], -v[3]} end
	return {
		LowerTorso = {-8, 6 * a, 5 * a}, UpperTorso = {0, 0, 0}, Head = {6 + 3 * b, 0, -14 * a},
		LeftUpperArm = haut, LeftLowerArm = bas, LeftHand = {0, 0, 0},
		RightUpperArm = miroir(haut), RightLowerArm = miroir(bas), RightHand = {0, 0, 0},
		LeftUpperLeg = {-62 + 6 * b, 0, 6}, LeftLowerLeg = {55 + 30 * b, 0, 0}, LeftFoot = {-10 - 8 * b, 0, 0},
		RightUpperLeg = {-62 - 6 * b, 0, -6}, RightLowerLeg = {55 - 30 * b, 0, 0}, RightFoot = {-10 + 8 * b, 0, 0},
	}, 0.8 + 0.15 * b
end

local anim = Instance.new("CurveAnimation")
anim.Name = "CuteFloatKick"
anim.Loop = true
anim.Priority = Enum.AnimationPriority.Action

local dossiers = {}
local function dossier(nom, parent)
	local f = Instance.new("Folder")
	f.Name, f.Parent = nom, parent
	dossiers[nom] = f
	return f
end
dossier("HumanoidRootPart", anim)
dossier("LowerTorso", dossiers.HumanoidRootPart)
dossier("UpperTorso", dossiers.LowerTorso)
dossier("Head", dossiers.UpperTorso)
for _, c in {"Left", "Right"} do
	dossier(c .. "UpperArm", dossiers.UpperTorso)
	dossier(c .. "LowerArm", dossiers[c .. "UpperArm"])
	dossier(c .. "Hand", dossiers[c .. "LowerArm"])
	dossier(c .. "UpperLeg", dossiers.LowerTorso)
	dossier(c .. "LowerLeg", dossiers[c .. "UpperLeg"])
	dossier(c .. "Foot", dossiers[c .. "LowerLeg"])
end

local function cle(courbe, t, v)
	courbe:InsertKey(FloatCurveKey.new(t, v, Enum.KeyInterpolationMode.Linear))
end

for nom in pose(0) do
	local rot = Instance.new("EulerRotationCurve")
	rot.Name, rot.RotationOrder = "Rotation", Enum.RotationOrder.XYZ
	local x, y, z = rot:X(), rot:Y(), rot:Z()
	for i = 0, DUREE / PAS do
		local t = i * PAS
		local r = pose(t)[nom]
		-- le personnage Roblox regarde vers -Z : X et Z sont inversés par rapport au web
		cle(x, t, math.rad(-r[1]))
		cle(y, t, math.rad(r[2]))
		cle(z, t, math.rad(-r[3]))
	end
	rot.Parent = dossiers[nom]
end

local position = Instance.new("Vector3Curve")
position.Name = "Position"
for i = 0, DUREE / PAS do
	local t = i * PAS
	local _, hauteur = pose(t)
	cle(position:X(), t, 0)
	cle(position:Y(), t, hauteur)
	cle(position:Z(), t, 0)
end
position.Parent = dossiers.LowerTorso

anim.Parent = game:GetService("ServerStorage")
game:GetService("Selection"):Set({anim})
print("CuteFloatKick créé dans ServerStorage")
