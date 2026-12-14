// The Plan screen's map: Leaflet (vendored) over OpenStreetMap's tiles. It
// draws the trip's points as lettered pins and an itinerary's legs as lines,
// one color per kind of travel, dashed where the leg is a guess. It keeps no
// trip state: plan.js hands it everything to show each time, and hears about
// clicks through onPick.
//
// Pins are Bootstrap-styled divs, not Leaflet's image markers, so no image
// files are needed and they follow the theme.
const TripMap = {
  map: null,
  pins: null,
  lines: null,
  onPick: null,

  // The color of each family of travel: CSS tokens, read when drawing so a
  // theme change is followed.
  colorOf( family ) {
    const token = {
      transit: "--app-accent",
      water: "--app-btn-info",
      flight: "--app-second",
      hail: "--app-btn-warning",
      self: "--app-btn-success",
      walk: "--app-btn-secondary",
    }[ family ] || "--app-btn-secondary";
    const style = getComputedStyle( document.documentElement );
    return style.getPropertyValue( token ).trim() || style.getPropertyValue( "--app-text" ).trim();
  },

  init( elementId , onPick ) {
    if ( this.map || typeof L === "undefined" ) return;
    this.onPick = onPick;
    this.map = L.map( elementId , { zoomControl: true , attributionControl: true } );
    L.tileLayer( "https://tile.openstreetmap.org/{z}/{x}/{y}.png" , {
      maxZoom: 19,
      // OpenStreetMap's tile servers block requests with no Referer, and the
      // app's pages send none off-site; the tiles send the origin only.
      referrerPolicy: "strict-origin-when-cross-origin",
      // The page sends Cross-Origin-Embedder-Policy: require-corp, so a tile
      // loads only as a CORS request (OpenStreetMap allows any origin).
      crossOrigin: "anonymous",
      attribution: "&copy; <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap</a>",
    } ).addTo( this.map );
    this.lines = L.layerGroup().addTo( this.map );
    this.pins = L.layerGroup().addTo( this.map );
    this.map.setView( [ 20 , 0 ] , 2 );
    this.map.on( "click" , ( event ) => {
      if ( this.onPick ) this.onPick( event.latlng.lat , event.latlng.lng );
    } );
  },

  resize() {
    if ( this.map ) this.map.invalidateSize();
  },

  pinLetter( index , count ) {
    if ( index === 0 ) return "A";
    if ( index === count - 1 ) return "B";
    return String( index );
  },

  drawPoints( points ) {
    if ( !this.map ) return;
    this.pins.clearLayers();
    const set = points.filter( ( point ) => point && point.lat != null );
    points.forEach( ( point , index ) => {
      if ( !point || point.lat == null ) return;
      const icon = L.divIcon( {
        className: "trip-pin",
        html: "<span class=\"badge rounded-pill text-bg-dark trip-pin-badge\">" + this.pinLetter( index , points.length ) + "</span>",
        iconSize: [ 28 , 28 ],
        iconAnchor: [ 14 , 14 ],
      } );
      const marker = L.marker( [ point.lat , point.lon ] , { icon: icon , title: point.name || "" } );
      this.pins.addLayer( marker );
    } );
    if ( set.length === 1 ) this.map.setView( [ set[ 0 ].lat , set[ 0 ].lon ] , Math.max( this.map.getZoom() , 12 ) );
  },

  drawItinerary( itinerary , fit ) {
    if ( !this.map ) return;
    this.lines.clearLayers();
    if ( !itinerary ) return;
    const bounds = [];
    itinerary.legs.forEach( ( leg ) => {
      const coords = leg.coords && leg.coords.length ? leg.coords : [ [ leg.origin.lat , leg.origin.lon ] , [ leg.destination.lat , leg.destination.lon ] ];
      coords.forEach( ( c ) => bounds.push( c ) );
      const line = L.polyline( coords , {
        color: this.colorOf( leg.family ),
        weight: leg.family === "walk" ? 4 : 6,
        opacity: 0.9,
        dashArray: leg.uncertain || leg.family === "walk" ? "8 8" : null,
      } );
      line.bindTooltip( leg.label || leg.mode );
      this.lines.addLayer( line );
      if ( leg.family !== "walk" ) {
        this.lines.addLayer( L.circleMarker( coords[ 0 ] , { radius: 5 , color: this.colorOf( leg.family ) , fillOpacity: 1 } ) );
      }
    } );
    if ( fit && bounds.length ) this.map.fitBounds( bounds , { padding: [ 30 , 30 ] } );
  },

  showHubs( hubs ) {
    if ( !this.map ) return;
    hubs.forEach( ( hub ) => {
      this.lines.addLayer( L.circleMarker( [ hub.stop.lat , hub.stop.lon ] , { radius: 7 , color: this.colorOf( "transit" ) , fillOpacity: 0.6 } )
        .bindTooltip( hub.stop.name ) );
    } );
    const bounds = hubs.map( ( hub ) => [ hub.stop.lat , hub.stop.lon ] );
    if ( bounds.length ) this.map.fitBounds( bounds , { padding: [ 40 , 40 ] , maxZoom: 14 } );
  },
};
