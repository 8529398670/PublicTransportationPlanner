// Prices & history: the prices a person saw, what a route's observations add up
// to (the outlook), and the history of a watched saved trip.
//
// Three cards on the Prices & history screen: "Log a price I saw", the outlook
// for a route (a hint, the numbers and a chart by days ahead), and the list of
// what was logged. The Saved trips screen (trips.js) calls
// PriceHistory.showTrip( trip , watch ) to fill its history card: the watch's
// last run and error, charts over time and the latest quotes with links.
//
// The planner calls PriceHistory.logSeen( prefill ) to open the form already
// filled: mode, origin, destination, lat, lon, travel_date, carrier, number
// and currency. lat and lon travel with the price so the server can tell the
// currency when none is typed.
const PriceHistory = {
  me: null,
  MODES: [
    "flight" , "rail" , "high_speed_rail" , "long_distance_rail" , "night_rail" , "bus" , "coach" , "ferry" , "boat" , "cruise" ,
    "subway" , "tram" , "cable" , "on_demand" , "taxi" , "rideshare" , "tuk_tuk" , "moto_taxi" , "shared_taxi" , "hitch" ,
    "rental_car" , "car" , "scooter" , "bike" , "rental_bike" , "walk" , "other",
  ],
  KINDS: [ "price" , "duration" , "delay" ],
  // Where the price being logged was seen and the trip it belongs to, when the
  // form was opened from the planner.
  context: { lat: null , lon: null , trip_id: null },
  SVG: "http://www.w3.org/2000/svg",
  // The trip whose history is on show, for its Check now and refreshes.
  shown: null,

  async init( me ) {
    this.me = me;
    Dom.show( Dom.get( "history-panel" ) , true );
    this.fillModes( Dom.get( "history-mode" ) , false );
    this.fillModes( Dom.get( "history-outlook-mode" ) , true );
    Dom.swap( Dom.get( "history-outlook-kind" ) , ...this.KINDS.map( ( kind ) => Dom.el( "option" , { text: I18n.get( "history.kind_" + kind ) , attrs: { value: kind } } ) ) );
    Dom.get( "history-date" ).value = "";
    Dom.onSubmit( Dom.get( "history-form" ) , ( event ) => this.onLog( event ) );
    Dom.onSubmit( Dom.get( "history-outlook-form" ) , ( event ) => this.onOutlook( event ) );
    Dom.get( "trip-history-close" ).addEventListener( "click" , () => this.closeTrip() );
    Pager.sortable( "history-table" , () => this.refreshList() );
    Pager.search( "history-table" , "history-search" , () => this.refreshList() );
    await this.refreshList();
  },

  fillModes( select , withAll ) {
    const options = this.MODES.map( ( mode ) => Dom.el( "option" , { text: I18n.get( "modes." + mode ) , attrs: { value: mode } } ) );
    if ( withAll ) options.unshift( Dom.el( "option" , { text: I18n.get( "history.all_modes" ) , attrs: { value: "" } } ) );
    Dom.swap( select , ...options );
  },

  number( value ) {
    return Number( value ).toLocaleString( [] , { maximumFractionDigits: 2 } );
  },

  money( amount , currency ) {
    return this.number( amount ) + " " + currency;
  },

  // A value as its kind shows it: an amount, a time, or minutes late.
  show( kind , value , currency ) {
    if ( value === null || value === undefined ) return "";
    if ( kind === "duration" ) return Plan.duration( value );
    if ( kind === "delay" ) return this.number( value ) + " " + I18n.get( "units.min" );
    return this.money( value , currency );
  },

  // The route key the server uses: from and to joined by an arrow. It compares
  // them in any case, so codes need no upper-casing here.
  routeKey( origin , destination ) {
    const tidy = ( text ) => text.split( /\s+/ ).filter( Boolean ).join( " " );
    return tidy( origin ) + "→" + tidy( destination );
  },

  // --- the form -----------------------------------------------------------------

  // Opens the log form on its screen, filled from what is known about a trip.
  logSeen( prefill ) {
    const known = prefill || {};
    const set = ( id , value ) => {
      const input = Dom.get( id );
      if ( input ) input.value = value === undefined || value === null ? "" : value;
    };
    Nav.show( "history" );
    set( "history-mode" , this.MODES.includes( known.mode ) ? known.mode : "flight" );
    set( "history-origin" , known.origin ? String( known.origin ).slice( 0 , 200 ) : "" );
    set( "history-destination" , known.destination ? String( known.destination ).slice( 0 , 200 ) : "" );
    set( "history-date" , known.travel_date ? String( known.travel_date ).slice( 0 , 10 ) : "" );
    set( "history-carrier" , known.carrier ? String( known.carrier ).slice( 0 , 100 ) : "" );
    set( "history-number" , known.number ? String( known.number ).slice( 0 , 100 ) : "" );
    set( "history-class" , "" );
    set( "history-amount" , "" );
    set( "history-currency" , known.currency ? String( known.currency ).toUpperCase() : "" );
    set( "history-notes" , "" );
    this.context = {
      lat: typeof known.lat === "number" ? known.lat : null,
      lon: typeof known.lon === "number" ? known.lon : null,
      trip_id: known.trip_id || null,
    };
    const amount = Dom.get( "history-amount" );
    amount.scrollIntoView( { block: "center" } );
    amount.focus( { preventScroll: true } );
  },

  // The form's values as the API's body, or null (with a toast) when one is wrong.
  read() {
    const text = ( id ) => Dom.get( "history-" + id ).value.trim();
    const amount = text( "amount" );
    const currency = text( "currency" ).toUpperCase();
    if ( text( "origin" ) === "" || text( "destination" ) === "" ) {
      Dom.toast( I18n.get( "history.bad_route" ) , "error" );
      return null;
    }
    if ( amount === "" || !( Number( amount ) >= 0 ) ) {
      Dom.toast( I18n.get( "history.bad_amount" ) , "error" );
      return null;
    }
    if ( currency !== "" && !/^[A-Z]{3}$/.test( currency ) ) {
      Dom.toast( I18n.get( "history.bad_currency" ) , "error" );
      return null;
    }
    return {
      mode: text( "mode" ),
      origin: text( "origin" ),
      destination: text( "destination" ),
      amount: Number( amount ),
      currency: currency,
      travel_date: text( "date" ),
      carrier: text( "carrier" ),
      number: text( "number" ),
      fare_class: text( "class" ),
      notes: text( "notes" ),
    };
  },

  async onLog( event ) {
    event.preventDefault();
    const body = this.read();
    if ( !body ) return;
    if ( !body.currency && this.context.lat !== null && this.context.lon !== null ) {
      body.lat = this.context.lat;
      body.lon = this.context.lon;
    }
    if ( this.context.trip_id ) body.trip_id = this.context.trip_id;
    let created;
    try {
      created = await Api.post( "/api/observations" , body );
    } catch ( error ) {
      App.showError( error.message );
      return;
    }
    const base = "/api/observations/" + encodeURIComponent( created.id );
    Undo.record( {
      label: I18n.get( "undo.seen_logged" ),
      undo: async () => { await Api.post( base + "/delete" ); await this.refreshList(); },
      redo: async () => { await Api.post( base + "/restore" ); await this.refreshList(); },
    } );
    Undo.saved( Dom.get( "history-form" ) );
    Dom.toast( I18n.get( "history.logged" ) , "ok" );
    this.context = { lat: null , lon: null , trip_id: null };
    [ "amount" , "carrier" , "number" , "class" , "notes" ].forEach( ( name ) => { Dom.get( "history-" + name ).value = ""; } );
    await Promise.all( [ this.refreshList() , this.outlookFor( created.origin , created.destination , "" , "price" ) ] );
  },

  // --- the outlook -----------------------------------------------------------------

  onOutlook( event ) {
    event.preventDefault();
    const origin = Dom.get( "history-outlook-origin" ).value.trim();
    const destination = Dom.get( "history-outlook-destination" ).value.trim();
    if ( origin === "" || destination === "" ) {
      Dom.toast( I18n.get( "history.need_route" ) , "error" );
      return Promise.resolve();
    }
    return this.run( this.routeKey( origin , destination ) , Dom.get( "history-outlook-mode" ).value , Dom.get( "history-outlook-kind" ).value );
  },

  // Fills the outlook form and shows the outlook.
  outlookFor( origin , destination , mode , kind ) {
    Dom.get( "history-outlook-origin" ).value = origin;
    Dom.get( "history-outlook-destination" ).value = destination;
    Dom.get( "history-outlook-mode" ).value = mode || "";
    Dom.get( "history-outlook-kind" ).value = kind || "price";
    return this.run( this.routeKey( origin , destination ) , mode || "" , kind || "price" );
  },

  // Shows a route's outlook from its key (as the observations carry it), for
  // the trip history's buttons.
  showOutlook( route , mode , kind ) {
    const parts = route.split( "→" );
    Nav.show( "history" );
    return this.outlookFor( parts[ 0 ] || "" , parts[ 1 ] || "" , mode , kind );
  },

  async run( route , mode , kind ) {
    let data;
    try {
      data = await Api.request( "/api/observations/outlook" + Api.query( { route: route , mode: mode , kind: kind } ) );
    } catch ( error ) {
      App.showError( error.message );
      return;
    }
    Dom.swap( Dom.get( "history-outlook" ) , this.outlookBlock( data ) );
  },

  fact( label , value ) {
    return Dom.el( "div" , { class: "col-6 col-md-3 col-xl-2" , children: [
      Dom.el( "div" , { class: "small text-body-secondary" , text: label } ),
      Dom.el( "div" , { class: "fw-semibold" , text: value } ),
    ] } );
  },

  outlookBlock( data ) {
    if ( data.count === 0 ) return Dom.el( "p" , { class: "text-body-secondary mb-0" , text: I18n.get( "history.outlook_empty" ) } );
    const kind = data.kind;
    const show = ( value ) => this.show( kind , value , data.currency );
    const parts = [
      Dom.el( "h4" , { class: "h6" , text: data.route + " · " + I18n.get( "history.kind_" + kind ) + ( data.currency ? " · " + data.currency : "" ) } ),
      Dom.el( "div" , { class: "row g-3" , children: [
        this.fact( I18n.get( "history.count_fact" ) , String( data.count ) ),
        this.fact( I18n.get( "history.typical_fact" ) , show( data.typical ) ),
        this.fact( I18n.get( "history.low_fact" ) , show( data.low ) ),
        this.fact( I18n.get( "history.high_fact" ) , show( data.high ) ),
        this.fact( I18n.get( "history.latest_fact" ) , data.latest ? show( data.latest.value ) : "" ),
      ] } ),
    ];
    if ( kind === "price" ) {
      parts.push( Dom.el( "p" , { class: "hist-hint mt-3 mb-0" , children: [
        Dom.el( "strong" , { text: I18n.get( "history.hint_heading" ) + ": " } ),
        Dom.el( "span" , { text: I18n.get( "history.hint_" + data.hint ) } ),
      ] } ) );
      if ( data.by_days_ahead.length ) {
        parts.push( this.bars( I18n.get( "history.chart_days_ahead" ) , data.by_days_ahead.map( ( row ) => ( { label: row.bucket , value: row.median , count: row.count } ) ) , show ) );
      }
    }
    if ( kind === "duration" && data.by_hour.length ) {
      parts.push( this.bars( I18n.get( "history.by_hour" ) , data.by_hour.map( ( row ) => ( { label: String( row.hour ) , value: row.median , count: row.count } ) ) , show ) );
    }
    if ( kind !== "delay" && data.by_weekday.length ) {
      parts.push( this.bars( I18n.get( "history.by_weekday" ) , data.by_weekday.map( ( row ) => ( {
        label: I18n.get( "history.weekday_" + row.weekday ).slice( 0 , 3 ) , value: row.median , count: row.count,
      } ) ) , show ) );
    }
    if ( kind === "delay" ) parts.push( this.numbers( data.by_number ) );
    return Dom.el( "div" , { children: parts } );
  },

  numbers( rows ) {
    const items = rows.map( ( row ) => Dom.el( "li" , { text: row.number + ": " + this.show( "delay" , row.median ) + " · "
      + I18n.get( "history.late_share" ).replace( "{share}" , () => Math.round( row.late_share * 100 ) + "%" )
      + " · " + I18n.get( "history.seen_count" ).replace( "{count}" , () => String( row.count ) ) } ) );
    return Dom.el( "div" , { class: "mt-3" , children: [
      Dom.el( "h5" , { class: "h6" , text: I18n.get( "history.by_number" ) } ),
      Dom.el( "ul" , { class: "mb-0" , children: items } ),
    ] } );
  },

  svg( tag , attrs ) {
    const node = document.createElementNS( this.SVG , tag );
    Object.entries( attrs || {} ).forEach( ( entry ) => node.setAttribute( entry[ 0 ] , entry[ 1 ] ) );
    return node;
  },

  svgText( text , x , y , anchor ) {
    const node = this.svg( "text" , { class: "paid-chart-label" , x: x , y: y , "text-anchor": anchor } );
    node.textContent = text;
    return node;
  },

  // A bar chart of items { label , value , count }, with the value as show()
  // words it. No library: rectangles and labels.
  bars( caption , items , show ) {
    const width = 480;
    const height = 150;
    const left = 52;
    const right = 10;
    const top = 12;
    const bottom = 24;
    const high = Math.max( ...items.map( ( item ) => item.value ) , 1 );
    const slot = ( width - left - right ) / items.length;
    const barWidth = Math.min( 48 , slot * 0.7 );
    const base = height - bottom;
    const svg = this.svg( "svg" , { viewBox: "0 0 " + width + " " + height , class: "paid-chart" , role: "img" , "aria-label": caption } );
    svg.appendChild( this.svg( "line" , { class: "paid-chart-axis" , x1: left , y1: base , x2: width - right , y2: base } ) );
    svg.appendChild( this.svg( "line" , { class: "paid-chart-axis" , x1: left , y1: top , x2: left , y2: base } ) );
    svg.appendChild( this.svgText( this.number( high ) , left - 4 , top + 4 , "end" ) );
    svg.appendChild( this.svgText( "0" , left - 4 , base + 4 , "end" ) );
    items.forEach( ( item , index ) => {
      const size = ( item.value / high ) * ( base - top );
      const middle = left + slot * index + slot / 2;
      const bar = this.svg( "rect" , { class: "hist-chart-bar" , x: ( middle - barWidth / 2 ).toFixed( 1 ) , y: ( base - size ).toFixed( 1 ) , width: barWidth.toFixed( 1 ) , height: size.toFixed( 1 ) } );
      const tip = this.svg( "title" );
      tip.textContent = item.label + ": " + show( item.value ) + " (" + I18n.get( "history.seen_count" ).replace( "{count}" , () => String( item.count ) ) + ")";
      bar.appendChild( tip );
      svg.appendChild( bar );
      svg.appendChild( this.svgText( item.label , middle.toFixed( 1 ) , height - 7 , "middle" ) );
    } );
    return Dom.el( "figure" , { class: "mt-3 mb-0" , children: [
      Dom.el( "figcaption" , { class: "small text-body-secondary" , text: caption } ),
      svg,
    ] } );
  },

  // A line over time of points { time (ms) , value }, with the value as show()
  // words it: the paid-fares chart's way, a polyline and dots.
  line( caption , points , show ) {
    const width = 480;
    const height = 140;
    const left = 52;
    const right = 10;
    const top = 10;
    const bottom = 22;
    const values = points.map( ( point ) => point.value );
    const low = Math.min( 0 , ...values );
    const high = Math.max( ...values ) || 1;
    const first = points[ 0 ].time;
    const span = points[ points.length - 1 ].time - first;
    const x = ( index ) => ( span === 0 ? left + ( width - left - right ) / 2 : left + ( ( points[ index ].time - first ) / span ) * ( width - left - right ) );
    const y = ( value ) => top + ( 1 - ( value - low ) / ( high - low ) ) * ( height - top - bottom );
    const day = ( time ) => new Date( time ).toLocaleDateString( [] , { dateStyle: "medium" } );
    const svg = this.svg( "svg" , { viewBox: "0 0 " + width + " " + height , class: "paid-chart" , role: "img" , "aria-label": caption + ": " + day( first ) + " – " + day( points[ points.length - 1 ].time ) } );
    svg.appendChild( this.svg( "line" , { class: "paid-chart-axis" , x1: left , y1: y( low ) , x2: width - right , y2: y( low ) } ) );
    svg.appendChild( this.svg( "line" , { class: "paid-chart-axis" , x1: left , y1: top , x2: left , y2: y( low ) } ) );
    svg.appendChild( this.svgText( this.number( high ) , left - 4 , top + 4 , "end" ) );
    svg.appendChild( this.svgText( this.number( low ) , left - 4 , y( low ) + 4 , "end" ) );
    svg.appendChild( this.svgText( day( first ) , left , height - 6 , "start" ) );
    if ( points.length > 1 ) {
      svg.appendChild( this.svgText( day( points[ points.length - 1 ].time ) , width - right , height - 6 , "end" ) );
      svg.appendChild( this.svg( "polyline" , { class: "paid-chart-line" , points: values.map( ( value , index ) => x( index ).toFixed( 1 ) + "," + y( value ).toFixed( 1 ) ).join( " " ) } ) );
    }
    values.forEach( ( value , index ) => {
      const dot = this.svg( "circle" , { class: "paid-chart-dot" , cx: x( index ).toFixed( 1 ) , cy: y( value ).toFixed( 1 ) , r: 3.5 } );
      const tip = this.svg( "title" );
      tip.textContent = new Date( points[ index ].time ).toLocaleString() + ": " + show( value );
      dot.appendChild( tip );
      svg.appendChild( dot );
    } );
    return Dom.el( "figure" , { class: "mb-3" , children: [
      Dom.el( "figcaption" , { class: "small text-body-secondary" , text: caption } ),
      svg,
    ] } );
  },

  // --- the list ---------------------------------------------------------------------

  renderRow( item ) {
    const route = item.origin + " → " + item.destination;
    const who = [ item.carrier , item.number , item.fare_class ].filter( Boolean ).join( " · " );
    const where = Dom.el( "td" , { class: "text-break" , children: [
      Dom.el( "div" , { text: route } ),
      who ? Dom.el( "div" , { class: "small text-body-secondary" , text: who } ) : null,
      item.notes ? Dom.el( "div" , { class: "small text-body-secondary" , text: item.notes } ) : null,
    ].filter( Boolean ) } );
    const cells = [
      Dom.el( "td" , { class: "text-nowrap" , children: [ Dom.when( item.observed_at ) ] } ),
      Dom.el( "td" , { class: "text-nowrap" , text: item.travel_date } ),
      Dom.el( "td" , { class: "text-nowrap" , text: I18n.get( "modes." + item.mode ) } ),
      where,
      Dom.el( "td" , { class: "text-nowrap" , text: this.money( item.value , item.currency ) } ),
      Dom.el( "td" , { class: "text-nowrap" , children: [ Dom.rowActions( route , [
        Dom.el( "button" , {
          class: "btn btn-sm btn-outline-primary",
          attrs: { type: "button" },
          text: I18n.get( "history.outlook_button" ),
          on: { click: () => this.outlookFor( item.origin , item.destination , item.mode , "price" ) },
        } ),
        Dom.el( "button" , {
          class: "btn btn-sm btn-outline-secondary",
          attrs: { type: "button" , "data-write": "" },
          text: I18n.get( "history.edit_button" ),
          on: { click: () => this.edit( item ) },
        } ),
        Dom.el( "button" , {
          class: "btn btn-sm btn-outline-danger",
          attrs: { type: "button" , "data-write": "" },
          text: I18n.get( "history.delete_button" ),
          on: { click: () => this.remove( item ) },
        } ),
      ] ) ] } ),
    ];
    Dom.get( "history-table" ).querySelector( "tbody" ).appendChild( Dom.el( "tr" , { children: cells } ) );
  },

  async refreshList() {
    const params = Pager.params( "history-table" );
    const fetchPage = ( offset ) => Api.request( "/api/observations" + Api.query( { source: "seen" , kind: "price" , offset: offset , ...params } ) );
    return Pager.load( "history-table" , "observations" , fetchPage , this.renderRow.bind( this ) );
  },

  // --- row actions ------------------------------------------------------------------

  // What the update route takes, from a sighting as the API shows it.
  fields( item ) {
    return {
      mode: item.mode, origin: item.origin, destination: item.destination, amount: item.value, currency: item.currency,
      travel_date: item.travel_date, carrier: item.carrier, number: item.number, fare_class: item.fare_class, notes: item.notes,
    };
  },

  async edit( item ) {
    const before = this.fields( item );
    let after = null;
    const update = ( values ) => Api.post( "/api/observations/" + encodeURIComponent( item.id ) + "/update" , values );
    const text = ( name , label , value , extra ) => Object.assign( { name: name , label: I18n.get( label ) , value: value } , extra || {} );
    const saved = await Dom.form( {
      title: I18n.get( "history.edit_title" ),
      fields: [
        text( "mode" , "history.mode_label" , item.mode , { type: "select" , options: this.MODES.map( ( mode ) => ( { value: mode , label: I18n.get( "modes." + mode ) } ) ) } ),
        text( "origin" , "history.from_label" , item.origin , { required: true , maxLength: 200 } ),
        text( "destination" , "history.to_label" , item.destination , { required: true , maxLength: 200 } ),
        text( "amount" , "history.amount_label" , item.value , { type: "number" , required: true , min: 0 , step: "any" } ),
        text( "currency" , "history.currency_label" , item.currency , { required: true , maxLength: 3 } ),
        text( "travel_date" , "history.date_label" , item.travel_date , { type: "date" } ),
        text( "carrier" , "history.carrier_label" , item.carrier , { maxLength: 100 } ),
        text( "number" , "history.number_label" , item.number , { maxLength: 100 } ),
        text( "fare_class" , "history.class_label" , item.fare_class , { maxLength: 100 } ),
        text( "notes" , "history.notes_label" , item.notes , { maxLength: 1000 } ),
      ],
      save: async ( values ) => {
        after = await update( {
          mode: values.mode, origin: values.origin, destination: values.destination, amount: values.amount,
          currency: values.currency.toUpperCase(), travel_date: values.travel_date || "", carrier: values.carrier,
          number: values.number, fare_class: values.fare_class, notes: values.notes,
        } );
      },
    } );
    if ( !saved || !after ) return;
    const changed = this.fields( after );
    Undo.record( {
      label: I18n.get( "undo.seen_edited" ),
      toast: true,
      undo: async () => { await update( before ); await this.refreshList(); },
      redo: async () => { await update( changed ); await this.refreshList(); },
    } );
    await this.refreshList();
  },

  async remove( item ) {
    const base = "/api/observations/" + encodeURIComponent( item.id );
    try {
      await Undo.run( {
        label: I18n.get( "undo.seen_deleted" ),
        toast: true,
        do: async () => { await Api.post( base + "/delete" ); await this.refreshList(); },
        undo: async () => { await Api.post( base + "/restore" ); await this.refreshList(); },
      } );
    } catch ( error ) {
      App.showError( error.message );
    }
  },

  // --- a saved trip's history --------------------------------------------------------

  closeTrip() {
    this.shown = null;
    Dom.show( Dom.get( "trip-history" ) , false );
  },

  // Every observation recorded for a trip, oldest first.
  async tripObservations( tripId ) {
    const found = [];
    let offset = 0;
    for ( let page = 0 ; page < 10 ; page++ ) {
      const data = await Api.request( "/api/observations" + Api.query( { trip_id: tripId , sort: "observed_at" , dir: "asc" , limit: 1000 , offset: offset } ) );
      found.push( ...data.observations );
      if ( data.next === null || data.next === undefined ) break;
      offset = data.next;
    }
    return found;
  },

  // Shows the history card of a saved trip. watch is the trip's watch as the
  // API shows it, or nothing when it has none.
  async showTrip( trip , watch ) {
    this.shown = trip;
    const card = Dom.get( "trip-history" );
    Dom.text( Dom.get( "trip-history-title" ) , I18n.get( "trips.history_title" ).replace( "{name}" , () => trip.name ) );
    Dom.show( card , true );
    let found;
    let current = watch || null;
    try {
      found = await this.tripObservations( trip.id );
      if ( !watch ) {
        const watches = await Api.request( "/api/watches" + Api.query( { limit: 1000 } ) );
        current = watches.watches.find( ( item ) => item.trip_id === trip.id ) || null;
      }
    } catch ( error ) {
      App.showError( error.message );
      return;
    }
    if ( this.shown !== trip ) return;
    const parts = [ this.watchBlock( trip , current ) ];
    if ( found.length === 0 ) parts.push( Dom.el( "p" , { class: "text-body-secondary mt-3 mb-0" , text: I18n.get( "history.trip_none" ) } ) );
    else parts.push( ...this.tripCharts( found ) , this.quotes( found ) , this.tripRoutes( found ) );
    Dom.swap( Dom.get( "trip-history-body" ) , ...parts );
    card.scrollIntoView( { block: "nearest" } );
  },

  watchBlock( trip , watch ) {
    const lines = [];
    if ( !watch || !watch.enabled ) lines.push( I18n.get( "history.trip_not_watched" ) );
    else lines.push( I18n.get( "history.trip_watched" ).replace( "{hours}" , () => String( watch.every_hours ) ) );
    const stamp = ( iso ) => ( iso ? new Date( iso ).toLocaleString() : I18n.get( "history.trip_never" ) );
    if ( watch ) {
      lines.push( I18n.get( "history.trip_last_run" ) + ": " + stamp( watch.last_run ) );
      if ( watch.enabled ) lines.push( I18n.get( "history.trip_next_run" ) + ": " + stamp( watch.next_run ) );
    }
    const button = Dom.el( "button" , {
      class: "btn btn-sm btn-outline-primary",
      attrs: { type: "button" , "data-write": "" },
      children: [ Dom.el( "i" , { class: "bi bi-arrow-repeat me-1" , attrs: { "aria-hidden": "true" } } ) , Dom.el( "span" , { text: I18n.get( "history.check_now" ) } ) ],
      on: { click: () => this.checkNow( trip ) },
    } );
    const children = [
      Dom.el( "div" , { class: "d-flex flex-wrap align-items-center justify-content-between gap-2" , children: [
        Dom.el( "div" , { children: lines.map( ( line ) => Dom.el( "div" , { class: "small" , text: line } ) ) } ),
        button,
      ] } ),
    ];
    if ( watch && watch.last_error ) {
      children.push( Dom.el( "div" , { class: "alert alert-warning small mt-2 mb-0 text-break" , attrs: { role: "status" } , text: I18n.get( "history.trip_last_error" ) + ": " + watch.last_error } ) );
    }
    return Dom.el( "div" , { children: children } );
  },

  async checkNow( trip ) {
    let done;
    Dom.toast( I18n.get( "history.checking" ) , "ok" );
    try {
      done = await Api.post( "/api/trips/" + encodeURIComponent( trip.id ) + "/check" );
    } catch ( error ) {
      App.showError( error.message );
      return;
    }
    Dom.toast( I18n.get( "history.checked" ).replace( "{count}" , () => String( done.recorded ) ) , done.error ? "error" : "ok" );
    if ( done.error ) App.showError( done.error );
    if ( typeof Trips !== "undefined" ) await Trips.refresh();
    await this.showTrip( trip , null );
  },

  // Charts over observation time, one per kind of best trip and mode, and one
  // per quoted route: the cheapest of each check.
  tripCharts( found ) {
    const groups = new Map();
    const add = ( key , title , kind , currency , observation ) => {
      if ( !groups.has( key ) ) groups.set( key , { title: title , kind: kind , currency: currency , byTime: new Map() } );
      const slot = groups.get( key ).byTime;
      const time = new Date( observation.observed_at ).getTime();
      const value = observation.value;
      slot.set( time , slot.has( time ) ? Math.min( slot.get( time ) , value ) : value );
    };
    found.forEach( ( item ) => {
      // Mid-sentence in the chart titles ("Best flight trip"), so lower case.
      const mode = I18n.get( "modes." + item.mode ).toLocaleLowerCase();
      if ( item.source === "plan" && item.kind === "duration" ) {
        add( "d|" + item.mode , I18n.get( "history.chart_duration" ).replace( "{mode}" , () => mode ) , "duration" , "" , item );
      } else if ( item.source === "plan" && item.kind === "price" ) {
        add( "p|" + item.mode + "|" + item.currency , I18n.get( "history.chart_price" ).replace( "{mode}" , () => mode ).replace( "{currency}" , () => item.currency ) , "price" , item.currency , item );
      } else if ( item.kind === "price" ) {
        add( "q|" + item.route + "|" + item.mode + "|" + item.currency , I18n.get( "history.chart_quote" ).replace( "{route}" , () => item.route ).replace( "{mode}" , () => mode ).replace( "{currency}" , () => item.currency ) , "price" , item.currency , item );
      }
    } );
    return Array.from( groups.values() ).slice( 0 , 8 ).map( ( group ) => {
      const points = Array.from( group.byTime.entries() ).sort( ( a , b ) => a[ 0 ] - b[ 0 ] ).map( ( entry ) => ( { time: entry[ 0 ] , value: entry[ 1 ] } ) );
      const show = ( value ) => ( group.kind === "duration" ? Plan.duration( value ) : this.money( value , group.currency ) );
      // Durations are in seconds; the chart's axis reads in minutes.
      const scaled = group.kind === "duration" ? points.map( ( point ) => ( { time: point.time , value: Math.round( point.value / 60 ) } ) ) : points;
      const words = group.kind === "duration" ? ( value ) => Plan.duration( value * 60 ) : show;
      return this.line( group.title , scaled , words );
    } );
  },

  // The latest quoted fares: the newest of each carrier, number, class and
  // source on a route, cheapest first, with a link when the source gave one.
  quotes( found ) {
    const latest = new Map();
    found.filter( ( item ) => item.kind === "price" && item.source !== "plan" && item.source !== "watch" ).forEach( ( item ) => {
      const key = [ item.route , item.mode , item.carrier , item.number , item.fare_class , item.source , item.currency ].join( "|" );
      const old = latest.get( key );
      if ( !old || old.observed_at <= item.observed_at ) latest.set( key , item );
    } );
    const rows = Array.from( latest.values() ).sort( ( a , b ) => ( a.observed_at < b.observed_at ? 1 : a.observed_at > b.observed_at ? -1 : a.value - b.value ) ).slice( 0 , 30 );
    const heading = Dom.el( "h4" , { class: "h6 mt-3" , text: I18n.get( "history.quotes_heading" ) } );
    if ( rows.length === 0 ) return Dom.el( "div" , { children: [ heading , Dom.el( "p" , { class: "text-body-secondary mb-0" , text: I18n.get( "history.quotes_empty" ) } ) ] } );
    const head = [ "route" , "who" , "travel" , "price" , "seen" , "source" ].map( ( name ) => Dom.el( "th" , { attrs: { scope: "col" } , text: I18n.get( "history.quote_" + name ) } ) );
    const body = rows.map( ( item ) => {
      const price = [ Dom.el( "span" , { text: this.money( item.value , item.currency ) } ) ];
      if ( item.cached ) price.push( Dom.el( "span" , { class: "badge text-bg-secondary ms-1" , text: I18n.get( "history.quote_cached" ) } ) );
      // Only a web address opens: a link from a service is data, not a script.
      if ( /^https?:\/\//i.test( item.link ) ) {
        price.push( Dom.el( "a" , { class: "ms-2" , text: I18n.get( "history.quote_open" ) , attrs: { href: item.link , target: "_blank" , rel: "noopener noreferrer" } } ) );
      }
      return Dom.el( "tr" , { children: [
        Dom.el( "td" , { class: "text-break" , text: item.route + " · " + I18n.get( "modes." + item.mode ) } ),
        Dom.el( "td" , { text: [ item.carrier , item.number , item.fare_class ].filter( Boolean ).join( " · " ) } ),
        Dom.el( "td" , { class: "text-nowrap" , text: item.travel_date } ),
        Dom.el( "td" , { class: "text-nowrap" , children: price } ),
        Dom.el( "td" , { class: "text-nowrap" , children: [ Dom.when( item.observed_at ) ] } ),
        Dom.el( "td" , { class: "text-nowrap" , text: I18n.get( "sources." + item.source ) || item.source } ),
      ] } );
    } );
    return Dom.el( "div" , { children: [
      heading,
      Dom.el( "div" , { class: "table-responsive" , children: [
        Dom.el( "table" , { class: "table table-sm align-middle mb-0" , children: [
          Dom.el( "thead" , { children: [ Dom.el( "tr" , { children: head } ) ] } ),
          Dom.el( "tbody" , { children: body } ),
        ] } ),
      ] } ),
    ] } );
  },

  // A button per route the trip has been seen on, to its outlook.
  tripRoutes( found ) {
    const seen = new Map();
    found.forEach( ( item ) => { seen.set( item.route + "|" + item.kind + "|" + item.mode , item ); } );
    const buttons = Array.from( seen.values() ).slice( 0 , 12 ).map( ( item ) => Dom.el( "button" , {
      class: "btn btn-sm btn-outline-secondary",
      attrs: { type: "button" },
      text: item.route + " · " + I18n.get( "history.kind_" + item.kind ) + " · " + I18n.get( "modes." + item.mode ),
      on: { click: () => this.showOutlook( item.route , item.mode , item.kind ) },
    } ) );
    return Dom.el( "div" , { class: "mt-3" , children: [
      Dom.el( "h4" , { class: "h6" , text: I18n.get( "history.routes_heading" ) } ),
      Dom.el( "div" , { class: "d-flex flex-wrap gap-2" , children: buttons } ),
    ] } );
  },
};
