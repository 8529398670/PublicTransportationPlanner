// Under each leg of the chosen way to go: where to book it, the sites that
// compare every seller, and every other way to ride that leg (all the buses,
// trains, ferries, flights and rides by road, from POST /api/journey/options).
// "Use this" puts one in the trip in the leg's place.
//
// Above the ways to go, the same list covers the whole stretch from one point
// of the trip to the next: the planner's own ways only change where it is
// quickest, so a direct bus can be missing from every leg's list. There "Use
// this" adds the ride as another way to go.
//
// Legs are looked up one at a time, the whole stretch and then the longest ride first, and each answer is kept for as
// long as the page is open: the timetable source is a shared free service.
const RideOptions = {
  KINDS: [ "bus" , "train" , "metro" , "ferry" , "flight" , "road" ],
  FEW: 4,               // departures shown per operator before "Show all"
  BEFORE_HOURS: 6,      // how long before the planned time the list starts
  answers: {},          // leg key -> { data } or { error }
  opened: {},           // leg key -> whether its list is open (unset: only the whole stretch's is)
  all: {},              // leg key + operator -> every departure shown
  queue: [],
  busy: false,

  key( leg ) {
    const at = ( p ) => p.lat.toFixed( 4 ) + "," + p.lon.toFixed( 4 );
    return [ at( leg.origin ) , at( leg.destination ) , leg.start , leg.operator , leg.mode ].join( "|" );
  },

  // A new set of results is about to be drawn: what was waiting is for legs
  // no longer on screen.
  reset() {
    this.queue = [];
  },

  // The block under one leg. It fills itself in once the answer is here.
  block( it , g , i , l ) {
    const leg = it.legs[ l ];
    const holder = Dom.el( "div" , { class: "ride-options mt-2" } );
    this.add( { holder: holder , leg: leg , g: g , i: i , l: l , it: it , key: this.key( leg ) , rank: this.isMain( it , leg ) ? 1 : 2 , before: this.BEFORE_HOURS } );
    return holder;
  },

  // The block for the whole stretch between two points of the trip.
  stretch( gap , g , ask ) {
    const leg = { origin: gap.origin , destination: gap.destination , start: ask.when || gap.itineraries[ 0 ].start , operator: "" , mode: "" , family: "" , links: [] };
    const holder = Dom.el( "div" , {} );
    const title = I18n.get( "ride_options.stretch" ).replace( "{from}" , () => gap.origin.name ).replace( "{to}" , () => gap.destination.name );
    this.add( { holder: holder , leg: leg , g: g , whole: true , key: "whole|" + this.key( leg ) , rank: 0 , before: ask.arrive_by ? 18 : 0 } );
    return Dom.el( "div" , { class: "card mb-2" , children: [ Dom.el( "div" , { class: "card-body p-2 p-sm-3" , children: [
      Dom.el( "h3" , { class: "h6" , text: title } ) , holder ,
    ] } ) ] } );
  },

  add( view ) {
    this.draw( view );
    if ( this.answers[ view.key ] ) return;
    this.queue.push( view );
    this.queue.sort( ( a , b ) => a.rank - b.rank );
    // Once every block of this drawing has joined the queue.
    setTimeout( () => this.work() , 0 );
  },

  isMain( it , leg ) {
    return it.legs.every( ( other ) => other.family === "walk" || other.seconds <= leg.seconds );
  },

  async work() {
    if ( this.busy ) return;
    this.busy = true;
    try {
      while ( this.queue.length ) {
        const view = this.queue.shift();
        if ( !this.answers[ view.key ] ) this.answers[ view.key ] = await this.load( view );
        if ( view.holder.isConnected ) this.draw( view );
      }
    } finally {
      this.busy = false;
    }
  },

  async load( view ) {
    const leg = view.leg;
    const planned = leg.start ? new Date( leg.start ).getTime() : Date.now();
    const from = Math.max( Date.now() , planned - view.before * 3600000 );
    const spot = ( p ) => ( { name: p.name.slice( 0 , 200 ) , lat: p.lat , lon: p.lon } );
    try {
      return { data: await Api.post( "/api/journey/options" , {
        origin: spot( leg.origin ) , destination: spot( leg.destination ) , when: new Date( from ).toISOString(),
        operator: ( leg.operator || "" ).slice( 0 , 200 ) , mode: leg.mode , planned_start: new Date( Math.max( Date.now() , planned ) ).toISOString(),
      } ) };
    } catch ( error ) {
      return { error: error.message };
    }
  },

  // --- drawing ----------------------------------------------------------------

  draw( view ) {
    const answer = this.answers[ view.key ];
    const data = answer && answer.data;
    const timed = [ "transit" , "water" , "flight" ].includes( view.leg.family );
    const parts = [];
    const book = data && data.book.length ? data.book : view.leg.links;
    if ( timed && book.length ) parts.push( this.links( I18n.get( "ride_options.book" ) , book , "btn-primary" ) );
    if ( data && data.compare.length ) parts.push( this.links( I18n.get( "ride_options.compare" ) , data.compare , "btn-outline-primary" ) );
    if ( !answer ) {
      parts.push( Dom.el( "div" , { class: "small text-body-secondary" , attrs: { role: "status" } , text: I18n.get( view.whole ? "ride_options.loading_stretch" : "ride_options.loading" ) } ) );
    } else if ( answer.error ) {
      parts.push( Dom.el( "div" , { class: "d-flex flex-wrap align-items-center gap-2 small" , children: [
        Dom.el( "span" , { text: I18n.get( "ride_options.failed" ) + " " + answer.error } ),
        Dom.el( "button" , { class: "btn btn-sm btn-outline-secondary" , attrs: { type: "button" } , text: I18n.get( "ride_options.retry" ) , on: { click: () => {
          delete this.answers[ view.key ];
          this.draw( view );
          this.queue.push( view );
          return this.work();
        } } } ),
      ] } ) );
    } else {
      parts.push( ...this.list( view , data ) );
    }
    Dom.swap( view.holder , ...parts );
  },

  links( label , links , style ) {
    return Dom.el( "div" , { class: "d-flex flex-wrap align-items-center gap-1 mb-1" , children: [
      Dom.el( "span" , { class: "small text-body-secondary me-1" , text: label } ),
      ...links.map( ( link ) => this.link( link , style ) ),
    ] } );
  },

  link( link , style ) {
    return Dom.el( "a" , {
      class: "btn btn-sm text-wrap text-start mw-100 " + style,
      attrs: { href: link.url , target: "_blank" , rel: "noopener noreferrer" },
      children: [ Dom.el( "i" , { class: "bi bi-box-arrow-up-right me-1" , attrs: { "aria-hidden": "true" } } ) , Dom.el( "span" , { text: this.operator( link.label ) } ) ],
    } );
  },

  // Feeds name FlixBus' and Greyhound's branches "Greyhound-us", "FlixBus-eu".
  operator( name ) {
    return name.replace( /^((?:Fares: )?(?:FlixBus|FlixTrain|Greyhound))-[a-z]{2}$/i , "$1" );
  },

  list( view , data ) {
    if ( !data.rides.length ) return [ Dom.el( "div" , { class: "small text-body-secondary" , text: I18n.get( "ride_options.none" ) } ) ];
    const open = this.opened[ view.key ] === undefined ? Boolean( view.whole ) : this.opened[ view.key ];
    const counts = this.KINDS.map( ( kind ) => [ kind , data.rides.filter( ( r ) => r.kind === kind ).length ] ).filter( ( [ , n ] ) => n );
    const toggle = Dom.el( "button" , {
      class: "btn btn-sm btn-outline-secondary text-wrap text-start",
      attrs: { type: "button" , "aria-expanded": open ? "true" : "false" },
      children: [
        Dom.el( "i" , { class: "bi me-1 " + ( open ? "bi-chevron-up" : "bi-chevron-down" ) , attrs: { "aria-hidden": "true" } } ),
        Dom.el( "span" , { text: I18n.get( view.whole ? "ride_options.all_stretch" : "ride_options.all" ) + " " + counts.map( ( [ kind , n ] ) => I18n.get( "ride_options.kind_" + kind ) + " (" + n + ")" ).join( " · " ) } ),
      ],
      on: { click: () => {
        this.opened[ view.key ] = !open;
        this.draw( view );
      } },
    } );
    if ( !open ) return [ toggle ];
    const groups = new Map();
    this.KINDS.forEach( ( kind ) => data.rides.filter( ( r ) => r.kind === kind ).forEach( ( ride ) => {
      const id = kind + "|" + ( kind === "road" || kind === "flight" ? "" : ride.operator );
      if ( !groups.has( id ) ) groups.set( id , { id: id , kind: kind , operator: kind === "road" || kind === "flight" ? "" : ride.operator , rides: [] } );
      groups.get( id ).rides.push( ride );
    } ) );
    const out = [ toggle , Dom.el( "div" , { class: "border rounded mt-2" , children: Array.from( groups.values() ).map( ( group ) => this.group( view , group ) ) } ) ];
    if ( data.problems.length ) {
      out.push( Dom.el( "div" , { class: "small text-body-secondary mt-1" , text: I18n.get( "plan.problems" ) + " " + data.problems.map( ( p ) => p.source + ": " + p.message ).join( "; " ) } ) );
    }
    return out;
  },

  group( view , group ) {
    const id = view.key + "|" + group.id;
    const whole = this.all[ id ] || group.rides.length <= this.FEW + 1;
    const shown = whole ? group.rides : this.nearest( view , group.rides );
    const title = group.operator ? this.operator( group.operator ) : I18n.get( "ride_options.kind_" + group.kind );
    const rows = [ Dom.el( "div" , { class: "d-flex align-items-center gap-2 mb-1" , children: [
      Plan.icon( group.rides[ 0 ].kind === "road" ? "taxi" : this.ridden( group.rides[ 0 ] ).mode ),
      Dom.el( "span" , { class: "fw-semibold" , text: title } ),
    ] } ) ];
    shown.forEach( ( ride ) => rows.push( this.row( view , ride ) ) );
    if ( !whole ) {
      rows.push( Dom.el( "button" , {
        class: "btn btn-sm btn-link px-0",
        attrs: { type: "button" },
        text: I18n.get( "ride_options.show_all" ).replace( "{count}" , String( group.rides.length ) ),
        on: { click: () => {
          this.all[ id ] = true;
          this.draw( view );
        } },
      } ) );
    }
    return Dom.el( "div" , { class: "p-2 border-bottom" , children: rows } );
  },

  // The few departures closest to the planned time, in order.
  nearest( view , rides ) {
    const planned = new Date( view.leg.start || Date.now() ).getTime();
    const gap = ( ride ) => Math.abs( new Date( ride.itinerary.start ).getTime() - planned );
    const close = rides.slice().sort( ( a , b ) => gap( a ) - gap( b ) ).slice( 0 , this.FEW );
    return rides.filter( ( ride ) => close.includes( ride ) );
  },

  // The ride an option is about: its longest timetabled leg.
  ridden( ride ) {
    const legs = ride.itinerary.legs;
    return legs.filter( ( leg ) => [ "transit" , "water" , "flight" ].includes( leg.family ) ).sort( ( a , b ) => b.seconds - a.seconds )[ 0 ] || legs[ 0 ];
  },

  row( view , ride ) {
    const it = ride.itinerary;
    const road = ride.kind === "road";
    const leg = this.ridden( ride );
    const facts = [];
    if ( !road ) facts.push( Plan.clock( it.start ) + " → " + Plan.clock( it.end , it.start ) );
    facts.push( Plan.duration( it.seconds ) );
    if ( !road ) facts.push( it.transfers === 0 ? I18n.get( "ride_options.direct" ) : it.transfers === 1 ? I18n.get( "plan.one_transfer" ) : it.transfers + " " + I18n.get( "plan.transfers" ) );
    // A train's or another bus company's own fare is rarely known: what is, is the ride to it.
    if ( Object.keys( it.costs ).length ) {
      const exact = it.legs.every( ( x ) => !x.cost || !x.cost.estimate );
      const cost = ( exact ? "" : "~" ) + Plan.costs( it.costs );
      const ticket = it.legs.some( ( x ) => x.scheduled && x.cost );
      facts.push( !Plan.unpriced( it ) ? cost : ticket ? cost + " " + I18n.get( "plan.plus_tickets" ) : I18n.get( "ride_options.station_rides" ).replace( "{cost}" , () => cost ) );
    }
    const name = road ? I18n.get( "modes." + leg.mode ) : leg.line || leg.number || I18n.get( "modes." + leg.mode );
    const first = it.legs.find( ( x ) => x.scheduled ) || it.legs[ 0 ];
    const last = it.legs.slice().reverse().find( ( x ) => x.scheduled ) || it.legs[ it.legs.length - 1 ];
    const text = [
      Dom.el( "div" , { class: "small" , children: [ Dom.el( "span" , { class: "fw-semibold me-2" , text: name } ) , Dom.el( "span" , { text: facts.join( " · " ) } ) ] } ),
    ];
    if ( !road ) text.push( Dom.el( "div" , { class: "small text-body-secondary" , text: first.origin.name + " → " + last.destination.name } ) );
    // What its fare is, or that it is sold out.
    const fare = it.legs.filter( ( x ) => x.scheduled && x.notes ).map( ( x ) => x.notes ).join( " " );
    if ( fare && !road && ride.kind !== "flight" ) text.push( Dom.el( "div" , { class: "small text-body-secondary" , text: fare } ) );
    const clash = road ? "" : this.clash( view , it );
    if ( clash ) text.push( Dom.el( "div" , { class: "small text-warning-emphasis" , text: I18n.get( "ride_options." + clash ) } ) );
    const links = ride.book.filter( ( link ) => !link.url.includes( "openstreetmap.org" ) );
    const buttons = links.map( ( link ) => this.link( link , "btn-outline-primary" ) );
    buttons.push( Dom.el( "button" , {
      class: "btn btn-sm btn-outline-secondary",
      attrs: { type: "button" , "aria-label": I18n.get( "ride_options.use" ) + ": " + name + " " + facts[ 0 ] },
      text: I18n.get( "ride_options.use" ),
      on: { click: () => this.use( view , ride ) },
    } ) );
    return Dom.el( "div" , { class: "d-flex flex-wrap justify-content-between align-items-center gap-2 py-1 ride-option" , children: [
      Dom.el( "div" , { class: "flex-grow-1 min-w-0" , children: text } ),
      Dom.el( "div" , { class: "d-flex flex-wrap gap-1 min-w-0 mw-100" , children: buttons } ),
    ] } );
  },

  // Whether a departure misses the timetabled ride before or after this leg.
  clash( view , option ) {
    if ( view.whole ) return "";
    const legs = view.it.legs;
    const before = legs.slice( 0 , view.l ).reverse().find( ( leg ) => leg.scheduled );
    const after = legs.slice( view.l + 1 ).find( ( leg ) => leg.scheduled );
    if ( before && new Date( option.start ) < new Date( before.end ) ) return "too_early";
    if ( after && new Date( option.end ) > new Date( after.start ) ) return "too_late";
    return "";
  },

  // --- using one ----------------------------------------------------------------

  use( view , ride ) {
    const gap = Plan.result.gaps[ view.g ];
    if ( view.whole ) return this.useWhole( view , gap , ride );
    const before = JSON.parse( JSON.stringify( gap.itineraries[ view.i ] ) );
    const after = this.placed( before , view.l , ride );
    const put = ( it ) => () => {
      gap.itineraries[ view.i ] = JSON.parse( JSON.stringify( it ) );
      Plan.render();
    };
    return Undo.run( { label: I18n.get( "plan.undo_swap" ) , toast: true , do: put( after ) , undo: put( before ) } );
  },

  // The ride as a way to go of its own, first in the list and chosen.
  useWhole( view , gap , ride ) {
    const before = { itineraries: gap.itineraries.slice() , chosen: Plan.chosen.slice() };
    return Undo.run( {
      label: I18n.get( "plan.undo_swap" ),
      toast: true,
      do: () => {
        gap.itineraries = [ JSON.parse( JSON.stringify( ride.itinerary ) ) ].concat( before.itineraries );
        Plan.chosen[ view.g ] = 0;
        Plan.render();
        const card = Dom.get( "plan-results" ).querySelector( ".card.border-primary" );
        if ( card ) card.scrollIntoView( { block: "nearest" } );
      },
      undo: () => {
        gap.itineraries = before.itineraries.slice();
        Plan.chosen = before.chosen.slice();
        Plan.render();
      },
    } );
  },

  // The itinerary with leg l replaced by the ride's legs. Legs with no
  // timetable move to meet it; timetabled ones stay, and a connection that no
  // longer works is said in the warnings.
  placed( it , l , ride ) {
    const out = JSON.parse( JSON.stringify( it ) );
    const fresh = JSON.parse( JSON.stringify( ride.itinerary.legs ) );
    const ms = ( x ) => new Date( x ).getTime();
    const iso = ( x ) => new Date( x ).toISOString().replace( /\.\d{3}Z$/ , "Z" );
    const span = ( leg ) => leg.seconds * 1000;
    const wait = ( leg ) => ( leg.wait_before || 0 ) * 1000;
    const next = out.legs[ l + 1 ];
    if ( ride.kind === "road" ) {
      const end = next && next.scheduled ? ms( next.start ) - wait( next ) : null;
      const start = end === null ? ms( l ? out.legs[ l - 1 ].end : out.legs[ l ].start ) : end - span( fresh[ 0 ] );
      fresh[ 0 ].start = iso( start );
      fresh[ 0 ].end = iso( start + span( fresh[ 0 ] ) );
    }
    out.legs.splice( l , 1 , ...fresh );
    const legs = out.legs;
    for ( let k = l - 1 ; k >= 0 && !legs[ k ].scheduled ; k-- ) {
      const end = ms( legs[ k + 1 ].start ) - wait( legs[ k + 1 ] );
      legs[ k ].end = iso( end );
      legs[ k ].start = iso( end - span( legs[ k ] ) );
    }
    for ( let k = l + fresh.length ; k < legs.length && !legs[ k ].scheduled ; k++ ) {
      const start = ms( legs[ k - 1 ].end ) + wait( legs[ k ] );
      legs[ k ].start = iso( start );
      legs[ k ].end = iso( start + span( legs[ k ] ) );
    }
    const missed = I18n.get( "ride_options.missed" );
    const broken = legs.some( ( leg , k ) => k > 0 && ms( leg.start ) < ms( legs[ k - 1 ].end ) );
    out.warnings = out.warnings.filter( ( w ) => w !== missed ).concat( broken ? [ missed ] : [] );
    out.sources = Array.from( new Set( out.sources.concat( ride.itinerary.sources ) ) );
    return this.total( out );
  },

  total( it ) {
    const legs = it.legs;
    const sum = ( test ) => legs.filter( test ).reduce( ( n , leg ) => n + leg.seconds , 0 );
    it.start = legs[ 0 ].start;
    it.end = legs[ legs.length - 1 ].end;
    it.seconds = Math.round( ( new Date( it.end ) - new Date( it.start ) ) / 1000 );
    it.transfers = Math.max( 0 , legs.filter( ( leg ) => leg.family !== "walk" ).length - 1 );
    it.walk_seconds = Math.round( sum( ( leg ) => leg.family === "walk" ) );
    it.hail_seconds = Math.round( sum( ( leg ) => leg.family === "hail" ) );
    it.uncertain_seconds = Math.round( sum( ( leg ) => leg.uncertain ) );
    it.waiting_seconds = Math.round( legs.slice( 1 ).reduce( ( n , leg , k ) => n + Math.max( 0 , new Date( leg.start ) - new Date( legs[ k ].end ) ) / 1000 , 0 ) );
    it.costs = {};
    legs.forEach( ( leg ) => { if ( leg.cost ) it.costs[ leg.cost.currency ] = Math.round( ( ( it.costs[ leg.cost.currency ] || 0 ) + leg.cost.amount ) * 100 ) / 100; } );
    it.cash = legs.some( ( leg ) => leg.cost && leg.cost.cash );
    return it;
  },
};
