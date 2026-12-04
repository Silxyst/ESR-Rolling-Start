-- ESR 0.7.0 | transporte HTTPS nativo do CSP. Nenhuma DLL Python.
local URL = 'https://esr-race-control.lessaispunk.workers.dev'
local function clock()
  if os.preciseClock then return os.preciseClock() end
  return os.time()
end
local function safeCall(f, ...)
  if type(f) ~= 'function' then return nil end
  local ok, result = pcall(f, ...)
  if ok then return result end
end
local function property(obj, key)
  if obj == nil then return nil end
  local ok, value = pcall(function() return obj[key] end)
  if ok then return value end
end
local function modelID(i)
  local id = safeCall(ac.getCarID, i)
  if type(id) ~= 'string' or id == '' then return nil end
  return id:lower()
end
local function driverName(i)
  return safeCall(ac.getDriverName, i) or ('Carro '..i)
end
local function carCount()
  return tonumber(property(ac.getSim(), 'carsCount')) or 0
end
local function newNet()
  return {state=nil, last=-math.huge, next=0, busy=false, started=0, seq=0, message='Aguardando conexão', authorized=false, token=nil, authEpoch=0}
end
local net = newNet()
local function fresh()
  return net.state ~= nil and clock()-net.last <= (net.ttl or 7)
end
local function acceptState(data)
  if type(data) ~= 'table' or type(data.categories) ~= 'table' or type(data.revision) ~= 'number' then return false end
  for _, v in pairs(data.categories) do
    if type(v)~='table' or not ({idle=true,formation=true,aborted=true,green=true})[v.phase] then return false end
  end
  if net.state and data.revision < net.state.revision then return false end
  net.state, net.last = data, clock()
  return true
end
local function request(method, path, payload, token, callback)
  if net.busy then return false end
  if not web or type(web.get)~='function' or not JSON or type(JSON.parse)~='function' then
    net.message='CSP sem API web/JSON disponível'; return false
  end
  local headers = {['Accept']='application/json'}
  if token then headers['Authorization']='Bearer '..token end
  local body
  if payload then
    local ok, val=pcall(JSON.stringify,payload)
    if not ok or type(val)~='string' then net.message='Falha ao codificar comando'; return false end
    body=val; headers['Content-Type']='application/json'
  end
  net.seq=net.seq+1
  local seq=net.seq
  net.busy=true; net.started=clock()
  local function done(err, response)
    if seq~=net.seq then return end
    net.busy=false
    local status=tonumber(property(response,'status')) or tonumber(property(response,'statusCode'))
    local data=nil
    local raw=property(response,'body')
    if type(raw)=='string' then local ok,v=pcall(JSON.parse,raw); if ok then data=v end end
    if status==nil and not err and type(data)=='table' then status=200 end
    if err or not status or status<200 or status>=300 then
      callback(false,data,status); return
    end
    callback(type(data)=='table',data,status)
  end
  local ok
  if method=='GET' then ok=pcall(web.get, URL..path, headers, done)
  else ok=pcall(web.post, URL..path, headers, body, done) end
  if not ok then
    net.busy=false; net.seq=net.seq+1; net.message='API HTTPS do CSP indisponível'; callback(false,nil,nil)
  end
  return ok
end
local function expire()
  if net.busy and clock()-net.started>8 then
    net.seq=net.seq+1; net.busy=false; net.authorized=false; net.last=-math.huge; net.message='Tempo de resposta excedido; tente novamente'
  end
end
local function poll(interval)
  expire()
  if net.busy or clock()<net.next then return end
  net.next=clock()+interval
  net.ttl=interval+5
  request('GET','/state',nil,nil,function(ok,data)
    if ok and acceptState(data) then
      if not net.authorized and not net.token then net.message='Conectado ao Worker' end
    else net.last=-math.huge; net.message='Sem conexão com o Worker' end
  end)
end
local function catOf(i, state)
  local model=modelID(i)
  local cat=(state.drivers or {})[driverName(i)] or (model and (state.car_models or {})[model])
  if cat and state.categories[cat] then return cat end
  return nil
end

-- HUD do piloto: alvo fixado pela ordem de formação, por categoria.
local cfg={min=7,idealMin=10,idealMax=14,max=18,limit=80,laneTolerance=2.5}
local target=nil; local lockKey=nil; local leader=false; local side=nil
local lastPhase=nil; local lastCat=nil; local flashUntil=0
local currentCat=nil; local current=nil; local previousRevision=nil
local function getCar(i) return safeCall(ac.getCar,i) end
local function order(cat,state,layout)
  local grid=(state.grid or {})[cat]
  local me=driverName(0)
  if type(grid)=='table' and #grid>0 then
    local lanes=grid
    if layout=='single' then
      local merged={}; local max=0
      for _,lane in ipairs(lanes) do max=math.max(max,#lane) end
      for i=1,max do for _,lane in ipairs(lanes) do if lane[i] then merged[#merged+1]=lane[i] end end end
      lanes={merged}
    end
    for j,lane in ipairs(lanes) do for k,n in ipairs(lane) do if n==me then
      local s=layout=='double' and (j==1 and 'ESQUERDA' or 'DIREITA') or nil
      if k==1 then return nil,true,s,true end
      for i=1,carCount()-1 do if driverName(i)==lane[k-1] then return i,false,s,true end end
      return nil,false,s,false
    end end end
  end
  local cars={}; local ranks={}; local good=true; local splines=true
  local meCar=getCar(0); local meSpline=tonumber(property(meCar,'splinePosition'))
  for i=0,carCount()-1 do
    local car=getCar(i)
    if car and (i==0 or property(car,'isConnected')~=false) and catOf(i,state)==cat then
      local rank=tonumber(property(car,'racePosition'))
      if not rank or rank<=0 or ranks[rank] then good=false else ranks[rank]=true end
      local spline=tonumber(property(car,'splinePosition'))
      local lap=tonumber(property(car,'lapCount'))
      if not spline or not meSpline then splines=false end
      local progress=(spline or 0)
      -- When official position is unavailable, unwrap around player near start/finish.
      if spline and meSpline then progress=(spline-meSpline+0.5)%1-0.5 end
      cars[#cars+1]={id=i,rank=rank or 0,progress=progress,lap=lap}
    end
  end
  if not good and not splines then return nil,false,nil,false end
  table.sort(cars,function(a,b)
    if good then return a.rank<b.rank end
    if a.progress==b.progress then return a.id<b.id end
    return a.progress>b.progress
  end)
  for i,c in ipairs(cars) do if c.id==0 then
    local step=layout=='double' and 2 or 1
    local s=layout=='double' and (i%2==1 and 'ESQUERDA' or 'DIREITA') or nil
    if i<=step then return nil,true,s,true end
    return cars[i-step].id,false,s,true
  end end
  return nil,false,nil,false
end
local function update()
  local p=current and current.phase or 'idle'
  poll((p=='formation' or p=='aborted' or (current and current.limit)) and 1 or (p=='green' and 5 or 2))
  if not fresh() then current=nil; lastPhase=nil; lastCat=nil; flashUntil=0; return end
  currentCat=catOf(0,net.state); current=currentCat and net.state.categories[currentCat] or nil
  if not current then lastPhase=nil; lastCat=nil; flashUntil=0; lockKey=nil; return end
  local phase=current.phase
  if phase=='green' and lastPhase=='formation' and lastCat==currentCat then flashUntil=clock()+3 end
  if phase~='green' then flashUntil=0 end
  lastPhase,lastCat=phase,currentCat
  local key=currentCat..':'..tostring(current.formation_id)..':'..tostring(current.layout)
  if phase=='idle' then lockKey=nil; target=nil; leader=false; side=nil end
  if (phase=='formation' or phase=='aborted') and lockKey~=key then
    local id,l,s,ok=order(currentCat,net.state,current.layout)
    target,leader,side=id,l,s
    if ok then lockKey=key end
  end
end
function script.update(dt) update() end
local colors={red=rgbm(1,0.22,0.23,1),yellow=rgbm(1,0.78,0.18,1),green=rgbm(0.2,0.95,0.38,1),neutral=rgbm(0.7,0.75,0.8,1),blue=rgbm(0.2,0.65,1,1),white=rgbm(0.95,0.96,1,1)}
local function distanceColor(gap)
  if gap==nil then return 'neutral' end
  if gap<cfg.min then return 'red' end
  if gap>=cfg.idealMin and gap<=cfg.idealMax then return 'green' end
  return 'yellow'
end
local function relative(me,other)
  local p,q,h=property(me,'position'),property(other,'position'),property(me,'look')
  if not p or not q or not h then return nil,nil end
  local dx,dz=q.x-p.x,q.z-p.z
  local norm=math.sqrt(h.x*h.x+h.z*h.z)
  if norm<0.01 or math.abs(q.y-p.y)>5 then return nil,nil end
  return (dz*h.x-dx*h.z)/norm,(dx*h.x+dz*h.z)/norm
end
local function length(car)
  return tonumber(property(property(car,'aabbSize'),'z')) or 4.8
end
local function rect(x,y,w,h,c)
  ui.drawRectFilled(vec2(x,y),vec2(x+w,y+h),c)
end
local function vehicle(x,y,c)
  rect(x-8,y-13,16,26,c); rect(x-5,y-8,10,7,rgbm(0.08,0.12,0.15,1))
  rect(x-6,y+8,4,2,colors.red); rect(x+2,y+8,4,2,colors.red)
end
local function radar(me,t,lat,long,gap)
  local p=ui.getCursor(); local avail=ui.availableSpace(); local w=math.max(120,math.min(300,avail.x)); local h=145
  local x=p.x; local y=p.y; local cx=x+w/2; local cy=y+109; local sx=11; local sy=2.5
  rect(x,y,w,h,rgbm(0.04,0.06,0.09,0.78))
  rect(x+3,y,1,h,colors.neutral); rect(x+w-4,y,1,h,colors.neutral)
  if t and lat and long then
    local tx=cx+lat*sx; local ty=cy-long*sy; local bumper=(length(me)+length(t))/2
    for d=0,24,2 do
      local yy=ty+(bumper+d)*sy
      local l=math.max(x+3,tx-18); local r=math.min(x+w-3,tx+18)
      if yy>y and yy<y+h-2 and r>l then rect(l,yy,r-l,2,colors[distanceColor(d)]) end
    end
  end
  for i=1,carCount()-1 do local c=getCar(i)
    if c and property(c,'isConnected')~=false then
      local a,b=relative(me,c)
      if a and b then local px,py=cx+a*sx,cy-b*sy
        if px>x+10 and px<x+w-10 and py>y+14 and py<y+h-14 then vehicle(px,py,i==target and colors.white or colors.neutral) end
      end
    end
  end
  vehicle(cx,cy,colors[gap and distanceColor(gap) or 'blue'])
  ui.dummy(vec2(w,h+3))
end
function script.windowMain(dt)
  update()
  if not fresh() then ui.textColored('SEM CONEXÃO - AGUARDE DIREÇÃO',colors.red); ui.textWrapped(net.message); return end
  if not current then ui.textColored('CARRO SEM CATEGORIA',colors.yellow); ui.textWrapped(modelID(0) or 'Modelo não detectado pelo CSP'); return end
  if current.phase=='green' then
    if clock()<flashUntil then
      local p=ui.getCursor(); local c=math.floor((flashUntil-clock())*2)%2==0 and colors.green or rgbm(0.12,0.42,0.17,0.6)
      ui.textColored('BANDEIRA VERDE — ACELERE!',colors.green)
      p=ui.getCursor(); for i=0,4 do
        if ui.drawCircleFilled then ui.drawCircleFilled(vec2(p.x+25+i*42,p.y+14),12,c) else rect(p.x+12+i*42,p.y+3,28,18,c) end
      end; ui.dummy(vec2(230,30))
    end
    return
  end
  if current.phase=='idle' and not current.limit then ui.text('AGUARDANDO DIREÇÃO | '..currentCat); return end
  local me=getCar(0)
  if current.phase=='aborted' then ui.textColored('LARGADA ABORTADA - NÃO ACELERE',colors.red)
  elseif current.phase=='formation' then ui.textColored(current.layout=='double' and ('MANTENHA A FILA '..(side or 'CORRETA')) or 'MANTENHA A FILA ÚNICA',colors.yellow) end
  if not me then ui.text('Telemetria indisponível'); return end
  if current.phase=='formation' or current.phase=='aborted' then
    local t=target and getCar(target) or nil
    if t and property(t,'isConnected')==false then t=nil end
    local lat,long=nil,nil; if t then lat,long=relative(me,t) end
    local gap=long and long-(length(me)+length(t))/2 or nil
    radar(me,t,lat,long,gap)
    if leader then ui.text('LÍDER DA FILA — MANTENHA O RITMO')
    elseif gap then
      local col=distanceColor(gap)
      ui.textColored(string.format('%.1f m | %s',math.max(0,gap),({red='MUITO PERTO',yellow='DISTÂNCIA REGULAR',green='DISTÂNCIA PERFEITA'})[col]),colors[col])
      ui.textWrapped('SIGA: '..driverName(target))
      if long<0 then ui.textColored('DEVOLVA A POSIÇÃO',colors.red)
      elseif math.abs(lat)>cfg.laneTolerance then ui.textColored(lat>0 and 'ALINHE À DIREITA' or 'ALINHE À ESQUERDA',colors.yellow)
      elseif gap>cfg.max then ui.textColored('APROXIME-SE',colors.yellow) end
    else ui.text('AGUARDANDO ALVO DA FORMAÇÃO') end
  end
  if current.limit then
    local speed=tonumber(property(me,'speedKmh'))
    ui.textColored(speed and string.format('%.0f km/h | LIMITE 80',speed) or 'LIMITE 80 km/h',speed and speed>80 and colors.red or colors.green)
    if speed and speed>80 then ui.textColored('REDUZA A VELOCIDADE',colors.red) end
  end
end
