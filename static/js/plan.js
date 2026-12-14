// The Plan screen: where you are, where you are going, any stops between,
// and how you are willing to get there. It asks POST /api/journey/plan and
// shows each way found as a card with a timeline of its legs; the chosen one
// is drawn on the map (tripmap.js).
//
// Every leg can be changed from its card:
// - a road leg's other rides (taxi, tuk-tuk, rideshare...) swap in place,
//   already priced;
// - "Keep this leg" fixes it and plans the rest of the trip round it;
// - "Replan from here" starts the trip again at that leg, at its time --
//   for when the bus never came.
// "Get me to the network" lists the busiest stops in reach of the start and
// the ride to each, for when nothing else works.
const Plan = {
  me: null,
  points: [],      // [ { text , name , lat , lon } ]
  fixed: {},       // gap index -> { mode , minutes , amount , currency , cash }
  active: 0,       // which point a map click fills
  result: null,
  chosen: [],      // per gap: the index of the itinerary picked
  lastAsk: null,

  MODE_GROUPS: [
    [ "transit" , [ "bus" , "coach" , "rail" , "high_speed_rail" , "long_distance_rail" , "night_rail" , "subway" , "tram" , "cable" , "on_demand" ] ],
    [ "water" , [ "ferry" , "boat" , "cruise" ] ],
    [ "flight" , [ "flight" ] ],
    [ "hail" , [ "taxi" , "rideshare" , "tuk_tuk" , "moto_taxi" , "shared_taxi" , "hitch" , "other" ] ],
    [ "self" , [ "rental_car" , "car" , "scooter" , "bike" , "rental_bike" , "walk" ] ],
  ],
  ICONS: {
    walk: "bi-person-walking", bike: "bi-bicycle", rental_bike: "bi-bicycle", scooter: "bi-scooter", car: "bi-car-front",
    rental_car: "bi-key", taxi: "bi-taxi-front", rideshare: "bi-phone", tuk_tuk: "bi-car-front-fill", moto_taxi: "bi-scooter",
    shared_taxi: "bi-people-fill", hitch: "bi-hand-thumbs-up", bus: "bi-bus-front", coach: "bi-bus-front-fill",
    rail: "bi-train-front", high_speed_rail: "bi-train-front-fill", long_distance_rail: "bi-train-front-fill",
    night_rail: "bi-train-front", subway: "bi-train-lightrail-front", tram: "bi-train-lightrail-front-fill",
    cable: "bi-signpost-split", on_demand: "bi-telephone", ferry: "bi-water", boat: "bi-water", cruise: "bi-life-preserver",
    flight: "bi-airplane", other: "bi-geo-alt",
  },

  init( me ) {
    this.me = me;
    Dom.show( Dom.get( "plan-panel" ) , true );
    this.points = [ this.blank() , this.blank() ];
    this.buildModes();
    this.renderPoints();
    const when = Dom.get( "plan-when" );
    when.value = this.localInput( new Date() );
    Dom.onSubmit( Dom.get( "plan-form" ) , ( event ) => {
      event.preventDefault();
      return this.run();
    } );
    Dom.onPress( Dom.get( "plan-add-stop" ) , () => this.addStop() );
    Dom.onPress( Dom.get( "plan-network" ) , () => this.network() );
    Dom.onPress( Dom.get( "plan-swap" ) , () => this.swapEnds() );
    // The map is made when the screen is first shown: Leaflet measures its box.
    const start = () => {
      TripMap.init( "plan-map" , ( lat , lon ) => this.pick( lat , lon ) );
      setTimeout( () => TripMap.resize() , 50 );
    };
    if ( !Dom.get( "plan-panel" ).hidden ) start();
    window.addEventListener( "nav" , ( event ) => {
      if ( event.detail && event.detail.screen === "plan" ) start();
    } );
    window.addEventListener( "resize" , () => TripMap.resize() );
    setTimeout( start , 300 );
  },

  blank() {
    return { text: "" , name: "" , lat: null , lon: null };
  },

  // --- the form -----------------------------------------------------------------

  buildModes() {
    const holder = Dom.get( "plan-modes" );
    const groups = this.MODE_GROUPS.map( ( [ family , modes ] ) => Dom.el( "div" , {
      class: "d-flex flex-wrap align-items-center gap-1",
      children: [ Dom.el( "span" , { class: "small text-body-secondary me-1 plan-family-label" , text: I18n.get( "families." + family ) } ) ]
        .concat( modes.map( ( mode ) => this.chip( mode , "plan-mode-" + mode , true ) ) ),
    } ) );
    Dom.swap( holder , ...groups );
  },

  chip( mode , id , checked ) {
    const input = Dom.el( "input" , { class: "btn-check" , attrs: { type: "checkbox" , id: id , autocomplete: "off" , value: mode } } );
    input.checked = checked;
    const label = Dom.el( "label" , {
      class: "btn btn-sm btn-outline-secondary",
      attrs: { for: id },
      children: [ this.icon( mode ) , Dom.el( "span" , { class: "ms-1" , text: I18n.get( "modes." + mode ) } ) ],
    } );
    return Dom.el( "span" , { children: [ input , label ] } );
  },

  icon( mode ) {
    return Dom.el( "i" , { class: "bi " + ( this.ICONS[ mode ] || "bi-geo-alt" ) , attrs: { "aria-hidden": "true" } } );
  },

  letter( index ) {
    if ( index === 0 ) return "A";
    if ( index === this.points.length - 1 ) return "B";
    return String( index );
  },

  renderPoints() {
    const rows = [];
    this.points.forEach( ( point , index ) => {
      rows.push( this.pointRow( point , index ) );
      if ( index < this.points.length - 1 ) rows.push( this.gapRow( index ) );
    } );
    Dom.swap( Dom.get( "plan-points" ) , ...rows );
    TripMap.drawPoints( this.points );
  },

  pointRow( point , index ) {
    const input = Dom.el( "input" , {
      class: "form-control",
      attrs: {
        type: "text", autocomplete: "off", "aria-label": I18n.get( index === 0 ? "plan.from" : index === this.points.length - 1 ? "plan.to" : "plan.via" ),
        placeholder: I18n.get( index === 0 ? "plan.from_placeholder" : index === this.points.length - 1 ? "plan.to_placeholder" : "plan.via_placeholder" ),
      },
    } );
    input.value = point.text || point.name || "";
    const list = Dom.el( "div" , { class: "list-group plan-suggestions" } );
    list.hidden = true;
    input.addEventListener( "focus" , () => { this.active = index; } );
    Dom.typed( input , () => this.suggest( input , list , index ) , 400 );
    input.addEventListener( "keydown" , ( event ) => {
      if ( event.key === "Enter" ) {
        event.preventDefault();
        this.resolve( input.value , index );
      }
    } );
    const buttons = [];
    if ( index === 0 ) {
      buttons.push( Dom.el( "button" , {
        class: "btn btn-outline-secondary",
        attrs: { type: "button" , title: I18n.get( "plan.here" ) , "aria-label": I18n.get( "plan.here" ) },
        children: [ Dom.el( "i" , { class: "bi bi-crosshair" , attrs: { "aria-hidden": "true" } } ) ],
        on: { click: () => this.locate( index ) },
      } ) );
    }
    if ( index > 0 && index < this.points.length - 1 ) {
      buttons.push( Dom.el( "button" , {
        class: "btn btn-outline-secondary",
        attrs: { type: "button" , title: I18n.get( "plan.remove_stop" ) , "aria-label": I18n.get( "plan.remove_stop" ) },
        children: [ Dom.el( "i" , { class: "bi bi-x-lg" , attrs: { "aria-hidden": "true" } } ) ],
        on: { click: () => this.removeStop( index ) },
      } ) );
    }
    const badge = Dom.el( "span" , { class: "input-group-text" , text: this.letter( index ) } );
    return Dom.el( "div" , { class: "position-relative" , children: [
      Dom.el( "div" , { class: "input-group" , children: [ badge , input , ...buttons ] } ),
      list,
    ] } );
  },

  gapRow( index ) {
    const fixed = this.fixed[ index ];
    const select = Dom.el( "select" , { class: "form-select form-select-sm" , attrs: { "aria-label": I18n.get( "plan.gap_how" ) } } );
    select.appendChild( Dom.el( "option" , { text: I18n.get( "plan.gap_plan" ) , attrs: { value: "" } } ) );
    this.MODE_GROUPS.forEach( ( [ family , modes ] ) => {
      const group = Dom.el( "optgroup" , { attrs: { label: I18n.get( "families." + family ) } } );
      modes.forEach( ( mode ) => group.appendChild( Dom.el( "option" , { text: I18n.get( "modes." + mode ) , attrs: { value: mode } } ) ) );
      select.appendChild( group );
    } );
    select.value = fixed ? fixed.mode : "";
    const extra = Dom.el( "div" , { class: "row g-2 mt-0" } );
    const fill = () => {
      const current = this.fixed[ index ];
      if ( !current ) {
        Dom.swap( extra );
        return;
      }
      const number = ( key , label , step ) => {
        const field = Dom.el( "input" , { class: "form-control form-control-sm" , attrs: { type: "number" , min: "0" , step: step , placeholder: I18n.get( label ) , "aria-label": I18n.get( label ) } } );
        field.value = current[ key ] == null ? "" : current[ key ];
        field.addEventListener( "change" , () => { current[ key ] = field.value === "" ? null : Number( field.value ); } );
        return field;
      };
      const currency = Dom.el( "input" , { class: "form-control form-control-sm text-uppercase" , attrs: { maxlength: "3" , placeholder: I18n.get( "plan.currency" ) , "aria-label": I18n.get( "plan.currency" ) } } );
      currency.value = current.currency || "";
      currency.addEventListener( "change" , () => { current.currency = currency.value.toUpperCase(); } );
      const cashId = "plan-cash-" + index;
      const cash = Dom.el( "input" , { class: "form-check-input" , attrs: { type: "checkbox" , id: cashId } } );
      cash.checked = !!current.cash;
      cash.addEventListener( "change" , () => { current.cash = cash.checked; } );
      Dom.swap( extra ,
        Dom.el( "div" , { class: "col-6 col-sm-3" , children: [ number( "minutes" , "plan.minutes" , "1" ) ] } ),
        Dom.el( "div" , { class: "col-6 col-sm-3" , children: [ number( "amount" , "plan.amount" , "any" ) ] } ),
        Dom.el( "div" , { class: "col-6 col-sm-3" , children: [ currency ] } ),
        Dom.el( "div" , { class: "col-6 col-sm-3 d-flex align-items-center" , children: [ Dom.el( "div" , { class: "form-check" , children: [
          cash , Dom.el( "label" , { class: "form-check-label" , attrs: { for: cashId } , text: I18n.get( "plan.cash" ) } ),
        ] } ) ] } ),
      );
    };
    select.addEventListener( "change" , () => {
      if ( select.value ) this.fixed[ index ] = Object.assign( { minutes: null , amount: null , currency: "" , cash: false } , this.fixed[ index ] || {} , { mode: select.value } );
      else delete this.fixed[ index ];
      fill();
    } );
    fill();
    return Dom.el( "div" , { class: "plan-gap ps-4 border-start ms-3" , children: [
      Dom.el( "div" , { class: "d-flex align-items-center gap-2" , children: [
        Dom.el( "i" , { class: "bi bi-arrow-down text-body-secondary" , attrs: { "aria-hidden": "true" } } ),
        select,
      ] } ),
      extra,
    ] } );
  },

  async suggest( input , list , index ) {
    const text = input.value.trim();
    this.points[ index ].text = text;
    if ( text.length < 3 || /^-?\d/.test( text ) || /^https?:/.test( text ) ) {
      list.hidden = true;
      return;
    }
    let found = [];
    try {
      const near = this.points.find( ( p ) => p.lat != null );
      const query = "?q=" + encodeURIComponent( text ) + ( near ? "&near_lat=" + near.lat + "&near_lon=" + near.lon : "" );
      found = ( await Api.request( "/api/places/search" + query ) ).places || [];
    } catch ( error ) {
      found = [];
    }
    const items = found.slice( 0 , 6 ).map( ( place ) => Dom.el( "button" , {
      class: "list-group-item list-group-item-action small",
      attrs: { type: "button" },
      text: place.label || place.name,
      on: { click: () => {
        list.hidden = true;
        this.set( index , { text: place.label || place.name , name: place.name , lat: place.lat , lon: place.lon } );
      } },
    } ) );
    Dom.swap( list , ...items );
    list.hidden = !items.length;
  },

  async resolve( text , index ) {
    if ( !text.trim() ) return;
    try {
      const place = await Api.post( "/api/places/resolve" , { text: text } );
      this.set( index , { text: place.label || place.name , name: place.name , lat: place.lat , lon: place.lon } );
    } catch ( error ) {
      Dom.toast( error.message , "danger" );
    }
  },

  set( index , value , quiet ) {
    const before = Object.assign( {} , this.points[ index ] );
    const apply = ( v ) => () => {
      this.points[ index ] = Object.assign( {} , v );
      this.renderPoints();
    };
    if ( quiet ) {
      apply( value )();
      return;
    }
    Undo.run( { label: I18n.get( "plan.undo_place" ) , do: apply( value ) , undo: apply( before ) } );
    const next = this.points.findIndex( ( p ) => p.lat == null );
    if ( next >= 0 ) this.active = next;
  },

  pick( lat , lon ) {
    const index = Math.min( this.active , this.points.length - 1 );
    const text = lat.toFixed( 5 ) + ", " + lon.toFixed( 5 );
    this.set( index , { text: text , name: I18n.get( "plan.dropped_pin" ) , lat: lat , lon: lon } );
  },

  locate( index ) {
    if ( !navigator.geolocation ) {
      Dom.toast( I18n.get( "plan.no_gps" ) , "warning" );
      return Promise.resolve();
    }
    return new Promise( ( done ) => {
      navigator.geolocation.getCurrentPosition( ( spot ) => {
        this.set( index , { text: I18n.get( "plan.my_location" ) , name: I18n.get( "plan.my_location" ) , lat: spot.coords.latitude , lon: spot.coords.longitude } );
        done();
      } , () => {
        Dom.toast( I18n.get( "plan.no_gps" ) , "warning" );
        done();
      } , { enableHighAccuracy: true , timeout: 15000 } );
    } );
  },

  addStop() {
    const before = { points: this.points.slice() , fixed: Object.assign( {} , this.fixed ) };
    Undo.run( {
      label: I18n.get( "plan.add_stop" ),
      do: () => {
        this.points.splice( this.points.length - 1 , 0 , this.blank() );
        this.shiftFixed( this.points.length - 2 , 1 );
        this.active = this.points.length - 2;
        this.renderPoints();
      },
      undo: () => this.restore( before ),
    } );
  },

  removeStop( index ) {
    const before = { points: this.points.slice() , fixed: Object.assign( {} , this.fixed ) };
    Undo.run( {
      label: I18n.get( "plan.remove_stop" ),
      do: () => {
        this.points.splice( index , 1 );
        delete this.fixed[ index ];
        delete this.fixed[ index - 1 ];
        this.shiftFixed( index , -1 );
        this.renderPoints();
      },
      undo: () => this.restore( before ),
    } );
  },

  swapEnds() {
    const before = { points: this.points.slice() , fixed: Object.assign( {} , this.fixed ) };
    Undo.run( {
      label: I18n.get( "plan.swap" ),
      do: () => {
        this.points = this.points.slice().reverse();
        const last = this.points.length - 2;
        const flipped = {};
        Object.keys( this.fixed ).forEach( ( key ) => { flipped[ last - Number( key ) ] = this.fixed[ key ]; } );
        this.fixed = flipped;
        this.renderPoints();
      },
      undo: () => this.restore( before ),
    } );
  },

  restore( state ) {
    this.points = state.points.slice();
    this.fixed = Object.assign( {} , state.fixed );
    this.renderPoints();
  },

  shiftFixed( from , by ) {
    const moved = {};
    Object.keys( this.fixed ).forEach( ( key ) => {
      const n = Number( key );
      moved[ n >= from ? n + by : n ] = this.fixed[ key ];
    } );
    this.fixed = moved;
  },

  checked( prefix ) {
    return Dom.all( "input[id^='" + prefix + "']:checked" , Dom.get( "plan-panel" ) ).map( ( input ) => input.value );
  },

  localInput( date ) {
    const pad = ( n ) => String( n ).padStart( 2 , "0" );
    return date.getFullYear() + "-" + pad( date.getMonth() + 1 ) + "-" + pad( date.getDate() ) + "T" + pad( date.getHours() ) + ":" + pad( date.getMinutes() );
  },

  ask() {
    const missing = this.points.findIndex( ( p ) => p.lat == null );
    if ( missing >= 0 ) throw new Error( I18n.get( "plan.need_points" ) );
    const whenText = Dom.get( "plan-when" ).value;
    const when = whenText ? new Date( whenText ).toISOString() : "";
    const fixed = Object.keys( this.fixed ).map( ( key ) => {
      const f = this.fixed[ key ];
      const out = { gap: Number( key ) , mode: f.mode , cash: !!f.cash };
      if ( f.minutes ) out.minutes = f.minutes;
      if ( f.amount != null ) out.amount = f.amount;
      if ( f.currency ) out.currency = f.currency;
      if ( f.notes ) out.notes = f.notes;
      return out;
    } );
    return {
      points: this.points.map( ( p ) => ( { name: ( p.name || p.text || "" ).slice( 0 , 200 ) , lat: p.lat , lon: p.lon } ) ),
      fixed: fixed,
      when: when,
      arrive_by: Dom.get( "plan-arrive" ).value === "arrive",
      modes: this.checked( "plan-mode-" ),
      sort: Dom.get( "plan-sort" ).value,
      main: Dom.get( "plan-main" ).value,
      max_walk_minutes: Number( Dom.get( "plan-walk" ).value ) || 20,
      max_access_minutes: Number( Dom.get( "plan-access" ).value ) || 60,
    };
  },

  // --- planning -------------------------------------------------------------------

  async run( override ) {
    let body;
    try {
      body = override || this.ask();
    } catch ( error ) {
      Dom.toast( error.message , "warning" );
      return;
    }
    if ( !body.modes.length ) {
      Dom.toast( I18n.get( "plan.need_modes" ) , "warning" );
      return;
    }
    this.lastAsk = body;
    const status = Dom.get( "plan-status" );
    Dom.text( status , I18n.get( "plan.working" ) );
    Dom.show( status , true );
    try {
      this.result = await Api.post( "/api/journey/plan" , body );
      this.chosen = this.result.gaps.map( () => 0 );
      this.render();
    } catch ( error ) {
      Dom.toast( error.message , "danger" );
    } finally {
      Dom.show( status , false );
    }
  },

  render() {
    const result = this.result;
    const holder = Dom.get( "plan-results" );
    const parts = [];
    const problems = Dom.get( "plan-problems" );
    if ( result.problems.length ) {
      Dom.swap( problems , Dom.el( "div" , { class: "small" , text: I18n.get( "plan.problems" ) } ) ,
        Dom.el( "ul" , { class: "small mb-0" , children: result.problems.map( ( p ) => Dom.el( "li" , { text: p.source + ": " + p.message } ) ) } ) );
    }
    Dom.show( problems , result.problems.length > 0 );
    const many = result.gaps.length > 1;
    result.gaps.forEach( ( gap , g ) => {
      if ( many ) {
        parts.push( Dom.el( "h3" , { class: "h6 mt-3" , text: this.letter( g ) + " → " + this.letter( g + 1 ) + ": " + gap.origin.name + " → " + gap.destination.name } ) );
      }
      if ( !gap.itineraries.length ) {
        parts.push( Dom.el( "p" , { class: "text-body-secondary" , text: I18n.get( "plan.nothing" ) } ) );
        return;
      }
      gap.itineraries.forEach( ( it , i ) => parts.push( this.card( it , g , i ) ) );
    } );
    if ( many && result.trip ) parts.unshift( this.summary( result.trip ) );
    if ( typeof Trips !== "undefined" && result.trip ) {
      parts.unshift( Dom.el( "div" , { class: "d-flex justify-content-end" , children: [ Dom.el( "button" , {
        class: "btn btn-sm btn-outline-primary",
        attrs: { type: "button" },
        children: [ Dom.el( "i" , { class: "bi bi-bookmark-plus me-1" , attrs: { "aria-hidden": "true" } } ) , Dom.el( "span" , { text: I18n.get( "plan.save" ) } ) ],
        on: { click: () => Trips.save( this.lastAsk , this.currentTrip() ) },
      } ) ] } ) );
    }
    Dom.swap( holder , ...parts );
    TripMap.drawItinerary( this.currentTrip() , true );
  },

  // The trip as now chosen: each gap's picked itinerary, joined.
  currentTrip() {
    if ( !this.result ) return null;
    const picked = this.result.gaps.map( ( gap , g ) => gap.itineraries[ this.chosen[ g ] || 0 ] ).filter( Boolean );
    if ( picked.length !== this.result.gaps.length ) return this.result.trip;
    if ( picked.length === 1 ) return picked[ 0 ];
    const legs = [].concat( ...picked.map( ( it ) => it.legs ) );
    const costs = {};
    picked.forEach( ( it ) => Object.entries( it.costs ).forEach( ( [ c , a ] ) => { costs[ c ] = Math.round( ( ( costs[ c ] || 0 ) + a ) * 100 ) / 100; } ) );
    return Object.assign( {} , picked[ 0 ] , {
      legs: legs, costs: costs, start: picked[ 0 ].start, end: picked[ picked.length - 1 ].end,
      seconds: ( new Date( picked[ picked.length - 1 ].end ) - new Date( picked[ 0 ].start ) ) / 1000,
      transfers: picked.reduce( ( n , it ) => n + it.transfers , 0 ) + picked.length - 1,
      cash: picked.some( ( it ) => it.cash ),
      warnings: [].concat( ...picked.map( ( it ) => it.warnings ) ),
    } );
  },

  summary( trip ) {
    return Dom.el( "div" , { class: "alert alert-light border mb-2" , children: [
      Dom.el( "div" , { class: "fw-semibold" , text: I18n.get( "plan.whole_trip" ) } ),
      Dom.el( "div" , { class: "small" , text: this.headline( trip ) } ),
    ] } );
  },

  // --- formatting -----------------------------------------------------------------

  duration( seconds ) {
    const minutes = Math.round( seconds / 60 );
    if ( minutes < 60 ) return minutes + " " + I18n.get( "units.min" );
    const days = Math.floor( minutes / 1440 );
    const hours = Math.floor( ( minutes % 1440 ) / 60 );
    const rest = minutes % 60;
    return ( days ? days + " " + I18n.get( "units.d" ) + " " : "" ) + hours + " " + I18n.get( "units.h" ) + ( rest ? " " + rest + " " + I18n.get( "units.min" ) : "" );
  },

  clock( iso , reference ) {
    if ( !iso ) return "";
    const date = new Date( iso );
    const time = date.toLocaleTimeString( [] , { hour: "2-digit" , minute: "2-digit" } );
    const ref = reference ? new Date( reference ) : new Date();
    if ( date.toDateString() === ref.toDateString() ) return time;
    return date.toLocaleDateString( [] , { weekday: "short" , day: "numeric" } ) + " " + time;
  },

  money( amount , currency ) {
    try {
      return new Intl.NumberFormat( [] , { style: "currency" , currency: currency , maximumFractionDigits: amount >= 100 ? 0 : 2 } ).format( amount );
    } catch ( error ) {
      return amount + " " + currency;
    }
  },

  costs( costs ) {
    const parts = Object.entries( costs || {} ).map( ( [ currency , amount ] ) => this.money( amount , currency ) );
    return parts.length ? parts.join( " + " ) : I18n.get( "plan.fare_unknown" );
  },

  headline( it ) {
    const transfers = it.transfers === 1 ? I18n.get( "plan.one_transfer" ) : it.transfers + " " + I18n.get( "plan.transfers" );
    return this.clock( it.start ) + " → " + this.clock( it.end , it.start ) + " · " + this.duration( it.seconds ) + " · " + this.costs( it.costs ) + " · " + transfers;
  },

  legLabel( leg ) {
    const number = leg.number && leg.number !== leg.line ? " " + leg.number : "";
    return I18n.get( "modes." + leg.mode ) + ( leg.line ? " " + leg.line : "" ) + number;
  },

  // --- one itinerary ----------------------------------------------------------------

  card( it , g , i ) {
    const selected = ( this.chosen[ g ] || 0 ) === i;
    const badges = [];
    if ( it.cash ) badges.push( Dom.badge( I18n.get( "plan.badge_cash" ) , "warning" ) );
    if ( it.uncertain_seconds > 0 ) badges.push( Dom.badge( I18n.get( "plan.badge_estimate" ) , "secondary" ) );
    if ( it.sources.includes( "bridge" ) ) badges.push( Dom.badge( I18n.get( "plan.badge_bridge" ) , "info" ) );
    it.sources.filter( ( s ) => s !== "bridge" ).forEach( ( s ) => badges.push( Dom.badge( I18n.get( "sources." + s ) || s , "light" ) ) );
    const header = Dom.el( "button" , {
      class: "btn btn-link text-start text-decoration-none text-body w-100 p-0",
      attrs: { type: "button" , "aria-expanded": selected ? "true" : "false" },
      children: [
        Dom.el( "div" , { class: "fw-semibold" , text: this.headline( it ) } ),
        this.strip( it ),
        Dom.el( "div" , { class: "d-flex flex-wrap gap-1 mt-1" , children: badges } ),
      ],
      on: { click: () => {
        this.chosen[ g ] = i;
        this.render();
      } },
    } );
    const children = [ header ];
    if ( selected ) {
      children.push( Dom.el( "ol" , { class: "list-group list-group-flush mt-2" , children: it.legs.map( ( leg , l ) => this.legRow( it , leg , g , i , l ) ) } ) );
      it.warnings.forEach( ( w ) => children.push( Dom.el( "div" , { class: "small text-warning-emphasis mt-1" , text: w } ) ) );
    }
    return Dom.el( "div" , { class: "card mb-2" + ( selected ? " border-primary" : "" ) , children: [ Dom.el( "div" , { class: "card-body p-2 p-sm-3" , children: children } ) ] } );
  },

  // The legs as one bar, each part as long as it takes.
  strip( it ) {
    const total = it.legs.reduce( ( n , leg ) => n + Math.max( leg.seconds , 60 ) , 0 );
    return Dom.el( "div" , { class: "d-flex mt-1 rounded overflow-hidden plan-strip" , children: it.legs.map( ( leg ) => {
      const part = Dom.el( "div" , {
        class: "plan-strip-part plan-family-" + leg.family + ( leg.uncertain ? " plan-uncertain" : "" ),
        attrs: { title: this.legLabel( leg ) + " · " + this.duration( leg.seconds ) },
        children: [ this.icon( leg.mode ) ],
      } );
      part.style.flexGrow = String( Math.max( leg.seconds , 60 ) / total );
      return part;
    } ) } );
  },

  legRow( it , leg , g , i , l ) {
    const lines = [
      Dom.el( "div" , { class: "d-flex align-items-center gap-2" , children: [
        Dom.el( "span" , { class: "plan-leg-icon plan-family-" + leg.family , children: [ this.icon( leg.mode ) ] } ),
        Dom.el( "span" , { class: "fw-semibold" , text: this.legLabel( leg ) } ),
        leg.operator ? Dom.el( "span" , { class: "small text-body-secondary" , text: leg.operator } ) : Dom.el( "span" ),
        leg.locked ? Dom.el( "i" , { class: "bi bi-lock" , attrs: { "aria-label": I18n.get( "plan.locked" ) } } ) : Dom.el( "span" ),
      ] } ),
      Dom.el( "div" , { class: "small" , text: leg.origin.name + " → " + leg.destination.name } ),
      Dom.el( "div" , { class: "small text-body-secondary" , text:
        this.clock( leg.start ) + "–" + this.clock( leg.end , leg.start ) + " · " + this.duration( leg.seconds )
        + ( leg.meters ? " · " + ( leg.meters / 1000 ).toFixed( leg.meters < 10000 ? 1 : 0 ) + " " + I18n.get( "units.km" ) : "" )
        + ( leg.cost ? " · " + ( leg.cost.estimate ? "~" : "" ) + this.money( leg.cost.amount , leg.cost.currency ) + ( leg.cost.cash ? " " + I18n.get( "plan.cash_short" ) : "" ) : "" ) } ),
    ];
    if ( leg.live ) lines.push( this.liveLine( leg.live ) );
    if ( leg.headsign ) lines.push( Dom.el( "div" , { class: "small text-body-secondary" , text: I18n.get( "plan.towards" ) + " " + leg.headsign } ) );
    if ( leg.notes ) lines.push( Dom.el( "div" , { class: "small" , text: leg.notes } ) );
    if ( leg.options.length ) {
      lines.push( Dom.el( "div" , { class: "d-flex flex-wrap gap-1 mt-1" , children: [ Dom.el( "span" , { class: "small text-body-secondary me-1" , text: I18n.get( "plan.or_take" ) } ) ]
        .concat( leg.options.map( ( option , o ) => Dom.el( "button" , {
          class: "btn btn-sm btn-outline-secondary",
          attrs: { type: "button" },
          children: [ this.icon( option.mode ) , Dom.el( "span" , { class: "ms-1" , text: I18n.get( "modes." + option.mode ) + " · " + this.duration( option.seconds )
            + ( option.cost ? " · ~" + this.money( option.cost.amount , option.cost.currency ) : "" ) } ) ],
          on: { click: () => this.swapOption( g , i , l , o ) },
        } ) ) ) } ) );
    }
    const actions = [];
    leg.links.forEach( ( link ) => actions.push( Dom.el( "a" , {
      class: "btn btn-sm btn-outline-primary",
      attrs: { href: link.url , target: "_blank" , rel: "noopener noreferrer" },
      children: [ Dom.el( "i" , { class: "bi bi-box-arrow-up-right me-1" , attrs: { "aria-hidden": "true" } } ) , Dom.el( "span" , { text: link.label } ) ],
    } ) ) );
    actions.push( Dom.el( "button" , {
      class: "btn btn-sm btn-outline-secondary",
      attrs: { type: "button" },
      children: [ Dom.el( "i" , { class: "bi bi-lock me-1" , attrs: { "aria-hidden": "true" } } ) , Dom.el( "span" , { text: I18n.get( "plan.keep_leg" ) } ) ],
      on: { click: () => this.keepLeg( g , leg , l , it.legs.length ) },
    } ) );
    actions.push( Dom.el( "button" , {
      class: "btn btn-sm btn-outline-secondary",
      attrs: { type: "button" },
      children: [ Dom.el( "i" , { class: "bi bi-arrow-repeat me-1" , attrs: { "aria-hidden": "true" } } ) , Dom.el( "span" , { text: I18n.get( "plan.replan_here" ) } ) ],
      on: { click: () => this.replanFrom( g , leg ) },
    } ) );
    if ( typeof PriceHistory !== "undefined" && [ "transit" , "flight" , "water" ].includes( leg.family ) ) {
      actions.push( Dom.el( "button" , {
        class: "btn btn-sm btn-outline-secondary",
        attrs: { type: "button" },
        children: [ Dom.el( "i" , { class: "bi bi-tag me-1" , attrs: { "aria-hidden": "true" } } ) , Dom.el( "span" , { text: I18n.get( "plan.log_seen" ) } ) ],
        on: { click: () => PriceHistory.logSeen( {
          mode: leg.mode, origin: leg.origin.name, destination: leg.destination.name, lat: leg.origin.lat, lon: leg.origin.lon,
          travel_date: ( leg.start || "" ).slice( 0 , 10 ), carrier: leg.operator || "", number: leg.number || leg.line || "",
          currency: leg.cost ? leg.cost.currency : "",
        } ) },
      } ) );
    }
    if ( typeof PaidFares !== "undefined" && leg.family !== "walk" ) {
      actions.push( Dom.el( "button" , {
        class: "btn btn-sm btn-outline-secondary",
        attrs: { type: "button" },
        children: [ Dom.el( "i" , { class: "bi bi-cash-coin me-1" , attrs: { "aria-hidden": "true" } } ) , Dom.el( "span" , { text: I18n.get( "plan.log_paid" ) } ) ],
        on: { click: () => this.logPaid( leg ) },
      } ) );
    }
    lines.push( Dom.el( "div" , { class: "d-flex flex-wrap gap-1 mt-2" , children: actions } ) );
    return Dom.el( "li" , { class: "list-group-item px-0" , children: lines } );
  },

  // "Live: 12 min late (Amtraker)", colored by how it is going.
  liveLine( live ) {
    const tone = { on_time: "success" , early: "info" , late: "warning" , cancelled: "danger" , scheduled: "secondary" }[ live.state ] || "secondary";
    let text = I18n.get( "plan.live_" + live.state );
    if ( live.delay_minutes != null && ( live.state === "late" || live.state === "early" ) ) {
      text = text.replace( "{minutes}" , String( Math.round( Math.abs( live.delay_minutes ) ) ) );
    }
    const source = I18n.get( "sources." + live.source ) || live.source;
    const parts = [ Dom.badge( text , tone ) ];
    parts.push( Dom.el( "span" , { class: "small text-body-secondary" , text: ( live.note ? live.note + " · " : "" ) + I18n.get( "plan.live_from" ) + " " + source } ) );
    return Dom.el( "div" , { class: "d-flex flex-wrap align-items-center gap-2" , children: parts } );
  },

  // Opens the fare log (paid.js) filled in from this leg: its ride, ends,
  // length and the fare the planner guessed, to be corrected to what was paid.
  logPaid( leg ) {
    const prefill = {
      mode: leg.mode,
      origin: leg.origin.name,
      destination: leg.destination.name,
      lat: leg.origin.lat,
      lon: leg.origin.lon,
      cash: !!( leg.cost && leg.cost.cash ),
    };
    if ( leg.meters ) prefill.meters = Math.round( leg.meters );
    if ( leg.seconds ) prefill.minutes = Math.max( 1 , Math.round( leg.seconds / 60 ) );
    if ( leg.cost ) {
      prefill.amount = leg.cost.amount;
      prefill.currency = leg.cost.currency;
    }
    PaidFares.log( prefill );
  },

  // A road leg's other ride, swapped in: its mode, time, fare and links.
  swapOption( g , i , l , o ) {
    const it = this.result.gaps[ g ].itineraries[ i ];
    const before = JSON.parse( JSON.stringify( it ) );
    Undo.run( {
      label: I18n.get( "plan.undo_swap" ),
      do: () => {
        const leg = it.legs[ l ];
        const option = leg.options[ o ];
        const old = { mode: leg.mode , seconds: leg.seconds , cost: leg.cost , links: leg.links.filter( ( k ) => !k.url.includes( "openstreetmap.org" ) ) };
        const osm = leg.links.filter( ( k ) => k.url.includes( "openstreetmap.org" ) );
        const delta = option.seconds - leg.seconds;
        leg.mode = option.mode;
        leg.seconds = option.seconds;
        leg.cost = option.cost;
        leg.links = option.links.concat( osm );
        leg.options[ o ] = old;
        // Before the first timetabled leg, a slower ride means leaving
        // earlier; after it, arriving later.
        const anchor = it.legs.findIndex( ( x ) => x.scheduled );
        const shift = ( x , s ) => new Date( new Date( x ).getTime() + s * 1000 ).toISOString().replace( ".000Z" , "Z" );
        if ( anchor === -1 || l > anchor ) {
          leg.end = shift( leg.end , delta );
          it.legs.slice( l + 1 ).forEach( ( x ) => { if ( !x.scheduled ) { x.start = shift( x.start , delta ); x.end = shift( x.end , delta ); } } );
          it.end = it.legs[ it.legs.length - 1 ].end;
        } else {
          leg.start = shift( leg.start , -delta );
          it.legs.slice( 0 , l ).forEach( ( x ) => { x.start = shift( x.start , -delta ); x.end = shift( x.end , -delta ); } );
          it.start = it.legs[ 0 ].start;
        }
        it.seconds = ( new Date( it.end ) - new Date( it.start ) ) / 1000;
        const costs = {};
        it.legs.forEach( ( x ) => { if ( x.cost ) costs[ x.cost.currency ] = Math.round( ( ( costs[ x.cost.currency ] || 0 ) + x.cost.amount ) * 100 ) / 100; } );
        it.costs = costs;
        it.cash = it.legs.some( ( x ) => x.cost && x.cost.cash );
        this.render();
      },
      undo: () => {
        this.result.gaps[ g ].itineraries[ i ] = JSON.parse( JSON.stringify( before ) );
        this.render();
      },
    } );
  },

  // Fix this leg as it is and plan the rest of the trip round it.
  keepLeg( g , leg , l , count ) {
    const ask = JSON.parse( JSON.stringify( this.lastAsk ) );
    const points = ask.points.slice();
    const inserted = [];
    if ( l > 0 ) inserted.push( { name: leg.origin.name.slice( 0 , 200 ) , lat: leg.origin.lat , lon: leg.origin.lon } );
    if ( l < count - 1 ) inserted.push( { name: leg.destination.name.slice( 0 , 200 ) , lat: leg.destination.lat , lon: leg.destination.lon } );
    points.splice( g + 1 , 0 , ...inserted );
    const lockedGap = g + ( l > 0 ? 1 : 0 );
    const fixed = ask.fixed.map( ( f ) => Object.assign( {} , f , { gap: f.gap > g ? f.gap + inserted.length : f.gap } ) ).filter( ( f ) => f.gap !== lockedGap );
    const spec = { gap: lockedGap , mode: leg.mode , minutes: Math.max( 1 , Math.round( leg.seconds / 60 ) ) , cash: !!( leg.cost && leg.cost.cash ) };
    if ( leg.cost ) {
      spec.amount = leg.cost.amount;
      spec.currency = leg.cost.currency;
    }
    fixed.push( spec );
    ask.points = points;
    ask.fixed = fixed;
    if ( g === 0 && l > 0 && leg.start ) {
      // Keep the clock: the start is now planned to reach this leg in time.
      ask.when = ask.when || "";
    }
    this.adopt( ask );
    return this.run( ask );
  },

  // Start again from where this leg begins, at its time: the bus never came.
  replanFrom( g , leg ) {
    const ask = JSON.parse( JSON.stringify( this.lastAsk ) );
    const here = { name: leg.origin.name.slice( 0 , 200 ) , lat: leg.origin.lat , lon: leg.origin.lon };
    ask.points = [ here ].concat( ask.points.slice( g + 1 ) );
    ask.fixed = ask.fixed.filter( ( f ) => f.gap > g ).map( ( f ) => Object.assign( {} , f , { gap: f.gap - g } ) );
    const now = new Date().toISOString();
    ask.when = leg.start && leg.start > now ? leg.start : now;
    ask.arrive_by = false;
    this.adopt( ask );
    return this.run( ask );
  },

  // Show a planned ask in the form, so what is on screen is what was asked.
  adopt( ask ) {
    const before = { points: this.points.slice() , fixed: Object.assign( {} , this.fixed ) };
    this.points = ask.points.map( ( p ) => ( { text: p.name , name: p.name , lat: p.lat , lon: p.lon } ) );
    this.fixed = {};
    ask.fixed.forEach( ( f ) => { this.fixed[ f.gap ] = Object.assign( {} , f ); } );
    if ( ask.when ) Dom.get( "plan-when" ).value = this.localInput( new Date( ask.when ) );
    this.renderPoints();
    Undo.record( { label: I18n.get( "plan.undo_replan" ) , do: () => this.adopt( ask ) , undo: () => this.restore( before ) } );
  },

  // --- back onto the network ---------------------------------------------------------

  async network() {
    let start = this.points[ 0 ];
    if ( start.lat == null ) {
      await this.locate( 0 );
      start = this.points[ 0 ];
      if ( start.lat == null ) return;
    }
    const status = Dom.get( "plan-status" );
    Dom.text( status , I18n.get( "plan.finding_network" ) );
    Dom.show( status , true );
    try {
      const answer = await Api.post( "/api/journey/network" , { lat: start.lat , lon: start.lon , name: ( start.name || "" ).slice( 0 , 200 ) ,
        modes: this.checked( "plan-mode-" ) } );
      const rows = answer.hubs.map( ( hub ) => Dom.el( "li" , { class: "list-group-item" , children: [
        Dom.el( "div" , { class: "fw-semibold" , text: hub.stop.name } ),
        Dom.el( "div" , { class: "small text-body-secondary" , text: I18n.get( "modes." + hub.leg.mode ) + " · " + this.duration( hub.leg.seconds )
          + ( hub.leg.cost ? " · ~" + this.money( hub.leg.cost.amount , hub.leg.cost.currency ) : "" ) } ),
        Dom.el( "button" , {
          class: "btn btn-sm btn-outline-primary mt-1",
          attrs: { type: "button" },
          text: I18n.get( "plan.go_via_stop" ),
          on: { click: () => this.viaHub( hub ) },
        } ),
      ] } ) );
      const body = rows.length
        ? [ Dom.el( "h3" , { class: "h6" , text: I18n.get( "plan.network_heading" ) } ) , Dom.el( "ul" , { class: "list-group" , children: rows } ) ]
        : [ Dom.el( "p" , { class: "text-body-secondary" , text: I18n.get( "plan.network_none" ) } ) ];
      Dom.swap( Dom.get( "plan-results" ) , ...body );
      TripMap.drawItinerary( null );
      TripMap.showHubs( answer.hubs );
    } catch ( error ) {
      Dom.toast( error.message , "danger" );
    } finally {
      Dom.show( status , false );
    }
  },

  viaHub( hub ) {
    const before = { points: this.points.slice() , fixed: Object.assign( {} , this.fixed ) };
    this.shiftFixed( 1 , 1 );
    this.points.splice( 1 , 0 , { text: hub.stop.name , name: hub.stop.name , lat: hub.stop.lat , lon: hub.stop.lon } );
    this.fixed[ 0 ] = { mode: hub.leg.mode , minutes: null , amount: null , currency: "" , cash: !!( hub.leg.cost && hub.leg.cost.cash ) };
    this.renderPoints();
    Undo.record( { label: I18n.get( "plan.go_via_stop" ) , do: () => this.viaHub( hub ) , undo: () => this.restore( before ) } );
    if ( this.points[ this.points.length - 1 ].lat != null ) return this.run();
    return null;
  },
};
