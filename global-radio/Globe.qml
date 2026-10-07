import QtQuick

Item {
  id: root

  property var stations: []
  property var countries: []
  property color foreground: "white"
  property color accent: "cyan"
  property real longitude: -20
  property real latitude: 18
  property real zoom: 1.0
  property real dragStartX: 0
  property real dragStartY: 0
  property real dragLongitude: 0
  property real dragLatitude: 0
  property var visiblePoints: []
  property var hoveredStation: null
  property var pendingHoverStation: null
  property real hoverX: 0
  property real hoverY: 0
  signal stationClicked(var station)

  function clamp(value, low, high) { return Math.max(low, Math.min(high, value)) }
  function wrap(value) {
    var result = (value + 180) % 360
    if (result < 0) result += 360
    return result - 180
  }
  function projection(lat, lon) {
    var radians = Math.PI / 180
    var phi = Number(lat) * radians
    var lambda = wrap(Number(lon) - root.longitude) * radians
    var phi0 = root.latitude * radians
    var x = Math.cos(phi) * Math.sin(lambda)
    var y = Math.cos(phi0) * Math.sin(phi) - Math.sin(phi0) * Math.cos(phi) * Math.cos(lambda)
    var depth = Math.sin(phi0) * Math.sin(phi) + Math.cos(phi0) * Math.cos(phi) * Math.cos(lambda)
    return { x: x, y: y, depth: depth }
  }
  function redraw() { canvas.requestPaint() }
  function stationAt(x, y, maximumDistance) {
    var closest = null
    var distance = maximumDistance
    for (var index = 0; index < root.visiblePoints.length; index++) {
      var point = root.visiblePoints[index]
      var dx = point.x - x
      var dy = point.y - y
      var next = Math.sqrt(dx * dx + dy * dy)
      if (next < distance) { closest = point.station; distance = next }
    }
    return closest
  }
  function updateHover(x, y) {
    root.hoverX = x
    root.hoverY = y
    var candidate = root.stationAt(x, y, 11)
    if (root.hoveredStation && candidate && root.hoveredStation.uuid === candidate.uuid) return
    if (root.pendingHoverStation && candidate && root.pendingHoverStation.uuid === candidate.uuid) return
    hoverDelay.stop()
    root.hoveredStation = null
    root.pendingHoverStation = candidate
    if (candidate) hoverDelay.start()
  }
  function clearHover() {
    hoverDelay.stop()
    root.pendingHoverStation = null
    root.hoveredStation = null
  }
  function focusRegion(lat, lon) {
    longitudeAnimation.stop()
    latitudeAnimation.stop()
    zoomAnimation.stop()
    var targetLongitude = Number(lon)
    while (targetLongitude - root.longitude > 180) targetLongitude -= 360
    while (targetLongitude - root.longitude < -180) targetLongitude += 360
    longitudeAnimation.from = root.longitude
    longitudeAnimation.to = targetLongitude
    latitudeAnimation.from = root.latitude
    latitudeAnimation.to = Number(lat)
    zoomAnimation.from = root.zoom
    zoomAnimation.to = 1.12
    longitudeAnimation.start()
    latitudeAnimation.start()
    zoomAnimation.start()
  }

  NumberAnimation { id: longitudeAnimation; target: root; property: "longitude"; duration: 520; easing.type: Easing.InOutCubic }
  NumberAnimation { id: latitudeAnimation; target: root; property: "latitude"; duration: 520; easing.type: Easing.InOutCubic }
  NumberAnimation { id: zoomAnimation; target: root; property: "zoom"; duration: 520; easing.type: Easing.InOutCubic }
  Timer {
    id: hoverDelay
    interval: 450
    onTriggered: root.hoveredStation = root.pendingHoverStation
  }

  onStationsChanged: { clearHover(); redraw() }
  onCountriesChanged: redraw()
  onLongitudeChanged: redraw()
  onLatitudeChanged: redraw()
  onZoomChanged: redraw()
  onWidthChanged: redraw()
  onHeightChanged: redraw()

  Canvas {
    id: canvas
    anchors.fill: parent
    antialiasing: true

    onPaint: {
      var context = getContext("2d")
      context.reset()
      var radius = Math.min(width, height) * 0.43 * root.zoom
      var cx = width / 2
      var cy = height / 2
      if (!isFinite(radius) || radius <= 0) return

      context.fillStyle = Qt.rgba(0.035, 0.05, 0.072, 0.98)
      context.beginPath()
      context.arc(cx, cy, radius, 0, Math.PI * 2)
      context.fill()
      context.strokeStyle = Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.35)
      context.lineWidth = 1.5
      context.stroke()

      context.strokeStyle = Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.12)
      context.lineWidth = 1
      for (var lat = -60; lat <= 60; lat += 30) {
        context.beginPath()
        var drawing = false
        for (var lon = -180; lon <= 180; lon += 3) {
          var p = root.projection(lat, lon)
          if (p.depth < 0) { drawing = false; continue }
          var px = cx + p.x * radius
          var py = cy - p.y * radius
          if (!drawing) { context.moveTo(px, py); drawing = true } else context.lineTo(px, py)
        }
        context.stroke()
      }
      for (var meridian = -150; meridian <= 180; meridian += 30) {
        context.beginPath()
        var line = false
        for (var latitude = -90; latitude <= 90; latitude += 3) {
          var q = root.projection(latitude, meridian)
          if (q.depth < 0) { line = false; continue }
          var qx = cx + q.x * radius
          var qy = cy - q.y * radius
          if (!line) { context.moveTo(qx, qy); line = true } else context.lineTo(qx, qy)
        }
        context.stroke()
      }

      var features = Array.isArray(root.countries) ? root.countries : []
      context.fillStyle = Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)
      context.strokeStyle = Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.58)
      context.lineWidth = Math.max(0.55, 0.85 * root.zoom)
      for (var featureIndex = 0; featureIndex < features.length; featureIndex++) {
        var geometry = features[featureIndex] ? features[featureIndex].geometry : null
        if (!geometry || !Array.isArray(geometry.coordinates)) continue
        var polygons = geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates
        for (var polygonIndex = 0; polygonIndex < polygons.length; polygonIndex++) {
          var rings = polygons[polygonIndex]
          if (!Array.isArray(rings)) continue
          for (var ringIndex = 0; ringIndex < rings.length; ringIndex++) {
            var ring = rings[ringIndex]
            if (!Array.isArray(ring) || ring.length < 3) continue
            context.beginPath()
            var segmentOpen = false
            var hasVisiblePoint = false
            for (var coordinateIndex = 0; coordinateIndex < ring.length; coordinateIndex++) {
              var coordinate = ring[coordinateIndex]
              var landPoint = root.projection(coordinate[1], coordinate[0])
              if (landPoint.depth <= 0) {
                if (segmentOpen) { context.closePath(); segmentOpen = false }
                continue
              }
              var landX = cx + landPoint.x * radius
              var landY = cy - landPoint.y * radius
              if (!segmentOpen) { context.moveTo(landX, landY); segmentOpen = true }
              else context.lineTo(landX, landY)
              hasVisiblePoint = true
            }
            if (segmentOpen) context.closePath()
            if (hasVisiblePoint) {
              if (ringIndex === 0) context.fill()
              context.stroke()
            }
          }
        }
      }

      var points = []
      var rows = Array.isArray(root.stations) ? root.stations : []
      for (var i = 0; i < rows.length; i++) {
        var station = rows[i]
        if (station.latitude === null || station.longitude === null) continue
        var point = root.projection(station.latitude, station.longitude)
        if (point.depth <= 0) continue
        var x = cx + point.x * radius
        var y = cy - point.y * radius
        var size = Math.max(0.8, (2.4 + point.depth * 1.9) / Math.pow(Math.max(1, root.zoom), 0.58))
        if (x < -size || x > width + size || y < -size || y > height + size) continue
        context.fillStyle = Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.48 + point.depth * 0.5)
        context.beginPath()
        context.arc(x, y, size, 0, Math.PI * 2)
        context.fill()
        points.push({ x: x, y: y, station: station, depth: point.depth })
      }
      if (root.zoom >= 4.0) {
        var occupied = []
        context.font = "10px sans-serif"
        context.textBaseline = "middle"
        context.lineWidth = 3
        context.strokeStyle = Qt.rgba(0.01, 0.015, 0.025, 0.92)
        context.fillStyle = Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.88)
        for (var labelIndex = 0; labelIndex < points.length && occupied.length < 90; labelIndex++) {
          var labelPoint = points[labelIndex]
          var label = String(labelPoint.station.name || "").slice(0, 34)
          if (!label) continue
          var metrics = context.measureText(label)
          var labelWidth = metrics.width
          var labelX = labelPoint.x + 5
          var labelY = labelPoint.y
          if (labelX + labelWidth > width - 3 || labelY < 7 || labelY > height - 7) continue
          var box = { left: labelX - 2, right: labelX + labelWidth + 2, top: labelY - 7, bottom: labelY + 7 }
          var overlaps = false
          for (var boxIndex = 0; boxIndex < occupied.length; boxIndex++) {
            var other = occupied[boxIndex]
            if (box.left < other.right && box.right > other.left && box.top < other.bottom && box.bottom > other.top) {
              overlaps = true
              break
            }
          }
          if (overlaps) continue
          context.strokeText(label, labelX, labelY)
          context.fillText(label, labelX, labelY)
          occupied.push(box)
        }
      }
      root.visiblePoints = points
    }
  }

  MouseArea {
    anchors.fill: parent
    hoverEnabled: true
    cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
    acceptedButtons: Qt.LeftButton
    onPressed: function(mouse) {
      root.clearHover()
      longitudeAnimation.stop()
      latitudeAnimation.stop()
      zoomAnimation.stop()
      root.dragStartX = mouse.x
      root.dragStartY = mouse.y
      root.dragLongitude = root.longitude
      root.dragLatitude = root.latitude
    }
    onPositionChanged: function(mouse) {
      if (!pressed) { root.updateHover(mouse.x, mouse.y); return }
      root.longitude = root.wrap(root.dragLongitude - (mouse.x - root.dragStartX) * 0.35 / root.zoom)
      root.latitude = root.clamp(root.dragLatitude + (mouse.y - root.dragStartY) * 0.25 / root.zoom, -75, 75)
    }
    onReleased: function(mouse) {
      var dx = mouse.x - root.dragStartX
      var dy = mouse.y - root.dragStartY
      if (Math.sqrt(dx * dx + dy * dy) > 5) return
      var closest = root.stationAt(mouse.x, mouse.y, 12)
      if (closest) root.stationClicked(closest)
    }
    onExited: root.clearHover()
    onWheel: function(wheel) {
      root.clearHover()
      root.zoom = root.clamp(root.zoom + (wheel.angleDelta.y > 0 ? 0.2 : -0.2), 0.65, 6.0)
    }
  }

  Rectangle {
    id: stationTooltip
    visible: root.hoveredStation !== null
    z: 10
    width: Math.min(240, root.width - 12)
    height: 54
    x: Math.max(6, Math.min(root.width - width - 6, root.hoverX + 14))
    y: Math.max(6, Math.min(root.height - height - 6, root.hoverY + 14))
    radius: 5
    color: "#f2181c24"
    border.width: 1
    border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.34)

    Column {
      anchors.fill: parent
      anchors.margins: 8
      spacing: 3
      Text {
        width: parent.width
        text: root.hoveredStation ? root.hoveredStation.name : ""
        textFormat: Text.PlainText
        elide: Text.ElideRight
        color: root.foreground
        font.pixelSize: 12
        font.bold: true
      }
      Text {
        width: parent.width
        text: root.hoveredStation
          ? [root.hoveredStation.country, root.hoveredStation.state, root.hoveredStation.codec,
             root.hoveredStation.bitrate ? root.hoveredStation.bitrate + " kbps" : ""]
              .filter(function(value) { return value }).join(" · ")
          : ""
        textFormat: Text.PlainText
        elide: Text.ElideRight
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.68)
        font.pixelSize: 10
      }
    }
  }
}
