// What I paid: a log of the fares the person really paid, and what it says.
//
// Three cards: the form that logs a fare, the history (a small chart of what
// was paid per km, or the amount when there is no distance, and the numbers
// from /api/paid-fares/summary), and the list with edit and delete.
//
// Plan's legs call PaidFares.log( prefill ) to open the form already filled
// from a leg: mode, origin, destination, lat, lon, meters, minutes, amount,
// currency, cash and trip_id. lat and lon are sent with the fare so the server
// can tell the country when none is typed; trip_id ties it to a saved trip.
const PaidFares = {
  me: null,
  MODES: [
    "taxi" , "rideshare" , "tuk_tuk" , "moto_taxi" , "shared_taxi" , "hitch" , "other" , "rental_car" , "car" , "scooter" ,
    "bike" , "rental_bike" , "walk" , "bus" , "coach" , "rail" , "high_speed_rail" , "long_distance_rail" , "night_rail" ,
    "subway" , "tram" , "cable" , "on_demand" , "ferry" , "boat" , "cruise" , "flight",
  ],
  // Where the fare being logged was paid and the trip it belongs to, when the
  // form was opened from a leg.
  context: { lat: null , lon: null , trip_id: null },
  SVG: "http://www.w3.org/2000/svg",

  async init( me ) {
    this.me = me;
    Dom.show( Dom.get( "paid-panel" ) , true );
    this.fillModes( Dom.get( "paid-mode" ) , false );
    this.fillModes( Dom.get( "paid-filter-mode" ) , true );
    Dom.get( "paid-date" ).value = this.today();
    Dom.onSubmit( Dom.get( "paid-form" ) , ( event ) => this.onLog( event ) );
    Dom.get( "paid-filter-country" ).addEventListener( "change" , () => this.refresh() );
    Dom.get( "paid-filter-mode" ).addEventListener( "change" , () => this.refresh() );
    Pager.sortable( "paid-table" , () => this.refreshList() );
    Pager.search( "paid-table" , "paid-search" , () => this.refreshList() );
    await this.refresh();
  },

  today() {
    const now = new Date();
    const pad = ( value ) => String( value ).padStart( 2 , "0" );
    return now.getFullYear() + "-" + pad( now.getMonth() + 1 ) + "-" + pad( now.getDate() );
  },

  fillModes( select , withAll ) {
    const options = this.MODES.map( ( mode ) => Dom.el( "option" , { text: I18n.get( "modes." + mode ) , attrs: { value: mode } } ) );
    if ( withAll ) options.unshift( Dom.el( "option" , { text: I18n.get( "paid.all_modes" ) , attrs: { value: "" } } ) );
    Dom.swap( select , ...options );
  },

  number( value ) {
    return Number( value ).toLocaleString( [] , { maximumFractionDigits: 2 } );
  },

  money( amount , currency ) {
    return this.number( amount ) + " " + currency;
  },

  // --- the form ---------------------------------------------------------------

  // Opens the log form on its screen, filled from what is known about a ride.
  log( prefill ) {
    const known = prefill || {};
    const set = ( id , value ) => {
      const input = Dom.get( id );
      if ( input ) input.value = value === undefined || value === null ? "" : value;
    };
    Nav.show( "paid" );
    set( "paid-mode" , this.MODES.includes( known.mode ) ? known.mode : "taxi" );
    set( "paid-country" , "" );
    set( "paid-currency" , known.currency ? String( known.currency ).toUpperCase() : "" );
    set( "paid-amount" , known.amount );
    Dom.get( "paid-cash" ).checked = Boolean( known.cash );
    set( "paid-date" , this.today() );
    set( "paid-origin" , known.origin ? String( known.origin ).slice( 0 , 200 ) : "" );
    set( "paid-destination" , known.destination ? String( known.destination ).slice( 0 , 200 ) : "" );
    set( "paid-km" , known.meters ? Math.round( known.meters / 10 ) / 100 : "" );
    set( "paid-minutes" , known.minutes ? Math.round( known.minutes * 10 ) / 10 : "" );
    set( "paid-notes" , "" );
    this.context = {
      lat: typeof known.lat === "number" ? known.lat : null,
      lon: typeof known.lon === "number" ? known.lon : null,
      trip_id: known.trip_id || null,
    };
    const amount = Dom.get( "paid-amount" );
    amount.scrollIntoView( { block: "center" } );
    amount.focus( { preventScroll: true } );
  },

  // The form's values as the API's body, or null (with a toast) when one is wrong.
  read( ids ) {
    const text = ( id ) => Dom.get( ids[ id ] ).value.trim();
    const country = text( "country" ).toUpperCase();
    const currency = text( "currency" ).toUpperCase();
    const amount = text( "amount" );
    if ( amount === "" || !( Number( amount ) >= 0 ) ) {
      Dom.toast( I18n.get( "paid.bad_amount" ) , "error" );
      return null;
    }
    if ( country !== "" && !/^[A-Z]{2}$/.test( country ) ) {
      Dom.toast( I18n.get( "paid.bad_country" ) , "error" );
      return null;
    }
    if ( currency !== "" && !/^[A-Z]{3}$/.test( currency ) ) {
      Dom.toast( I18n.get( "paid.bad_currency" ) , "error" );
      return null;
    }
    const km = text( "km" );
    const minutes = text( "minutes" );
    const body = {
      mode: text( "mode" ),
      amount: Number( amount ),
      country: country,
      currency: currency,
      cash: Dom.get( ids.cash ).checked,
      paid_on: text( "date" ),
      origin: text( "origin" ),
      destination: text( "destination" ),
      notes: text( "notes" ),
    };
    if ( km !== "" ) body.meters = Math.round( Number( km ) * 1000 );
    if ( minutes !== "" ) body.minutes = Number( minutes );
    return body;
  },

  async onLog( event ) {
    event.preventDefault();
    const body = this.read( {
      mode: "paid-mode", country: "paid-country", currency: "paid-currency", amount: "paid-amount", cash: "paid-cash",
      date: "paid-date", origin: "paid-origin", destination: "paid-destination", km: "paid-km", minutes: "paid-minutes", notes: "paid-notes",
    } );
    if ( !body ) return;
    if ( !body.country && this.context.lat !== null && this.context.lon !== null ) {
      body.lat = this.context.lat;
      body.lon = this.context.lon;
    }
    if ( this.context.trip_id ) body.trip_id = this.context.trip_id;
    let created;
    try {
      created = await Api.post( "/api/paid-fares" , body );
    } catch ( error ) {
      App.showError( error.message );
      return;
    }
    const base = "/api/paid-fares/" + encodeURIComponent( created.id );
    Undo.record( {
      label: I18n.get( "undo.paid_logged" ),
      undo: async () => { await Api.post( base + "/delete" ); await this.refresh(); },
      redo: async () => { await Api.post( base + "/restore" ); await this.refresh(); },
    } );
    Undo.saved( Dom.get( "paid-form" ) );
    Dom.toast( I18n.get( "paid.logged" ) , "ok" );
    this.context = { lat: null , lon: null , trip_id: null };
    [ "paid-amount" , "paid-origin" , "paid-destination" , "paid-km" , "paid-minutes" , "paid-notes" ].forEach( ( id ) => { Dom.get( id ).value = ""; } );
    Dom.get( "paid-cash" ).checked = false;
    await this.refresh();
  },

  // --- reloading --------------------------------------------------------------

  async refresh() {
    Pager.filters[ "paid-table" ] = this.filters();
    await Promise.all( [ this.refreshList() , this.refreshHistory() ] );
  },

  filters() {
    const found = {};
    const country = Dom.get( "paid-filter-country" ).value.trim().toUpperCase();
    const mode = Dom.get( "paid-filter-mode" ).value;
    if ( /^[A-Z]{2}$/.test( country ) ) found.country = country;
    if ( mode ) found.mode = mode;
    return found;
  },

  // --- the history ------------------------------------------------------------

  async refreshHistory() {
    const filters = this.filters();
    let data;
    try {
      data = await Api.request( "/api/paid-fares/summary" + Api.query( { country: filters.country || "" } ) );
    } catch ( error ) {
      App.showError( error.message );
      return;
    }
    const rows = data.summaries.filter( ( row ) => !filters.mode || row.mode === filters.mode );
    const holder = Dom.get( "paid-history" );
    if ( rows.length === 0 ) {
      Dom.swap( holder , Dom.el( "p" , { class: "text-body-secondary mb-0" , text: I18n.get( "paid.history_empty" ) } ) );
      return;
    }
    Dom.swap( holder , ...rows.map( ( row ) => this.block( row ) ) );
  },

  fact( label , value ) {
    return Dom.el( "div" , { class: "col-6 col-md-3" , children: [
      Dom.el( "div" , { class: "small text-body-secondary" , text: label } ),
      Dom.el( "div" , { class: "fw-semibold" , text: value } ),
    ] } );
  },

  block( row ) {
    const title = I18n.get( "paid.block_title" )
      .replace( "{mode}" , () => I18n.get( "modes." + row.mode ) )
      .replace( "{currency}" , () => row.currency )
      .replace( "{count}" , () => String( row.count ) );
    const none = I18n.get( "paid.none" );
    const rate = row.rate;
    const facts = [
      this.fact( I18n.get( "paid.median_amount" ) , this.money( row.median_amount , row.currency ) ),
      this.fact( I18n.get( "paid.median_per_km" ) , row.median_per_km === null ? none : this.money( row.median_per_km , row.currency ) ),
      this.fact( I18n.get( "paid.median_per_min" ) , row.median_per_min === null ? none : this.money( row.median_per_min , row.currency ) ),
      this.fact( I18n.get( "paid.period" ) , row.first_paid_on === row.last_paid_on ? row.first_paid_on : row.first_paid_on + " – " + row.last_paid_on ),
    ];
    const suggestion = I18n.get( "paid.suggested" )
      .replace( "{base}" , () => this.number( rate.base ) )
      .replace( "{per_km}" , () => this.number( rate.per_km ) )
      .replace( "{minimum}" , () => this.number( rate.minimum ) )
      .replace( "{currency}" , () => row.currency );
    return Dom.el( "div" , { class: "paid-block mb-4" , children: [
      Dom.el( "h4" , { class: "h6" , text: title } ),
      this.chart( row ),
      Dom.el( "div" , { class: "row g-3 mt-1" , children: facts } ),
      Dom.el( "p" , { class: "small text-body-secondary mt-2 mb-0" , text: suggestion } ),
    ] } );
  },

  svg( tag , attrs ) {
    const node = document.createElementNS( this.SVG , tag );
    Object.entries( attrs || {} ).forEach( ( entry ) => node.setAttribute( entry[ 0 ] , entry[ 1 ] ) );
    return node;
  },

  // A line over time of the amount per km, or of the amount when fewer than two
  // of the fares have a distance. No library: a polyline and dots.
  chart( row ) {
    const perKm = row.history.filter( ( point ) => point.per_km !== null );
    const useKm = perKm.length >= 2;
    const points = useKm ? perKm : row.history;
    const caption = I18n.get( useKm ? "paid.chart_per_km" : "paid.chart_amount" ).replace( "{currency}" , () => row.currency );
    const values = points.map( ( point ) => ( useKm ? point.per_km : point.amount ) );
    const times = points.map( ( point ) => new Date( point.paid_on + "T00:00:00Z" ).getTime() );
    const width = 480;
    const height = 140;
    const left = 52;
    const right = 10;
    const top = 10;
    const bottom = 22;
    const low = Math.min( 0 , ...values );
    const high = Math.max( ...values ) || 1;
    const first = times[ 0 ];
    const span = times[ times.length - 1 ] - first;
    const x = ( index ) => ( span === 0
      ? ( left + ( width - left - right ) / 2 )
      : left + ( ( times[ index ] - first ) / span ) * ( width - left - right ) );
    const y = ( value ) => top + ( 1 - ( value - low ) / ( high - low ) ) * ( height - top - bottom );

    const svg = this.svg( "svg" , {
      viewBox: "0 0 " + width + " " + height, class: "paid-chart", role: "img", "aria-label": caption + ": " + row.first_paid_on + " – " + row.last_paid_on,
    } );
    svg.appendChild( this.svg( "line" , { class: "paid-chart-axis" , x1: left , y1: y( low ) , x2: width - right , y2: y( low ) } ) );
    svg.appendChild( this.svg( "line" , { class: "paid-chart-axis" , x1: left , y1: top , x2: left , y2: y( low ) } ) );
    const label = ( text , atX , atY , anchor ) => {
      const node = this.svg( "text" , { class: "paid-chart-label" , x: atX , y: atY , "text-anchor": anchor } );
      node.textContent = text;
      return node;
    };
    svg.appendChild( label( this.number( high ) , left - 4 , top + 4 , "end" ) );
    svg.appendChild( label( this.number( low ) , left - 4 , y( low ) + 4 , "end" ) );
    svg.appendChild( label( points[ 0 ].paid_on , left , height - 6 , "start" ) );
    if ( points.length > 1 ) svg.appendChild( label( points[ points.length - 1 ].paid_on , width - right , height - 6 , "end" ) );
    if ( points.length > 1 ) {
      svg.appendChild( this.svg( "polyline" , { class: "paid-chart-line" , points: values.map( ( value , index ) => x( index ).toFixed( 1 ) + "," + y( value ).toFixed( 1 ) ).join( " " ) } ) );
    }
    values.forEach( ( value , index ) => {
      const dot = this.svg( "circle" , { class: "paid-chart-dot" , cx: x( index ).toFixed( 1 ) , cy: y( value ).toFixed( 1 ) , r: 3.5 } );
      const tip = this.svg( "title" );
      tip.textContent = points[ index ].paid_on + ": " + this.money( value , row.currency ) + ( useKm ? "/km" : "" );
      dot.appendChild( tip );
      svg.appendChild( dot );
    } );
    return Dom.el( "figure" , { class: "mb-0" , children: [
      Dom.el( "figcaption" , { class: "small text-body-secondary" , text: caption } ),
      svg,
    ] } );
  },

  // --- the list ---------------------------------------------------------------

  renderRow( fare ) {
    const route = [ fare.origin , fare.destination ].filter( Boolean ).join( " → " );
    const where = Dom.el( "td" , { class: "text-break" , children: [
      route ? Dom.el( "div" , { text: route } ) : null,
      fare.notes ? Dom.el( "div" , { class: "small text-body-secondary" , text: fare.notes } ) : null,
    ].filter( Boolean ) } );
    const how = [];
    if ( fare.meters !== null ) how.push( this.number( fare.meters / 1000 ) + " km" );
    if ( fare.minutes !== null ) how.push( this.number( fare.minutes ) + " " + I18n.get( "units.min" ) );
    const amount = Dom.el( "td" , { class: "text-nowrap" , children: [
      Dom.el( "span" , { text: this.money( fare.amount , fare.currency ) } ),
      fare.cash ? Dom.el( "span" , { class: "badge text-bg-secondary ms-1" , text: I18n.get( "paid.cash_badge" ) } ) : null,
    ].filter( Boolean ) } );
    const cells = [
      Dom.el( "td" , { class: "text-nowrap" , text: fare.paid_on } ),
      Dom.el( "td" , { class: "text-nowrap" , text: I18n.get( "modes." + fare.mode ) } ),
      where,
      amount,
      Dom.el( "td" , { class: "text-nowrap" , text: how.join( " · " ) } ),
      Dom.el( "td" , { class: "text-nowrap" , text: fare.country } ),
      Dom.el( "td" , { class: "text-nowrap" , children: [ Dom.rowActions( route || I18n.get( "modes." + fare.mode ) , [
        Dom.el( "button" , {
          class: "btn btn-sm btn-outline-secondary",
          attrs: { type: "button" , "data-write": "" },
          text: I18n.get( "paid.edit_button" ),
          on: { click: () => this.edit( fare ) },
        } ),
        Dom.el( "button" , {
          class: "btn btn-sm btn-outline-danger",
          attrs: { type: "button" , "data-write": "" },
          text: I18n.get( "paid.delete_button" ),
          on: { click: () => this.remove( fare ) },
        } ),
      ] ) ] } ),
    ];
    Dom.get( "paid-table" ).querySelector( "tbody" ).appendChild( Dom.el( "tr" , { children: cells } ) );
  },

  async refreshList() {
    const params = Pager.params( "paid-table" );
    const fetchPage = ( offset ) => Api.request( "/api/paid-fares" + Api.query( { offset: offset , ...params } ) );
    return Pager.load( "paid-table" , "paid_fares" , fetchPage , this.renderRow.bind( this ) );
  },

  // --- row actions ------------------------------------------------------------

  // What the update route takes, from a fare as the API shows it.
  fields( fare ) {
    const found = {
      mode: fare.mode, amount: fare.amount, country: fare.country, currency: fare.currency, cash: fare.cash,
      paid_on: fare.paid_on, origin: fare.origin, destination: fare.destination, notes: fare.notes,
    };
    if ( fare.meters !== null ) found.meters = fare.meters;
    if ( fare.minutes !== null ) found.minutes = fare.minutes;
    return found;
  },

  async edit( fare ) {
    const before = this.fields( fare );
    let after = null;
    const update = ( values ) => Api.post( "/api/paid-fares/" + encodeURIComponent( fare.id ) + "/update" , values );
    const text = ( name , label , value , extra ) => Object.assign( { name: name , label: I18n.get( label ) , value: value } , extra || {} );
    const saved = await Dom.form( {
      title: I18n.get( "paid.edit_title" ),
      fields: [
        text( "mode" , "paid.mode_label" , fare.mode , { type: "select" , options: this.MODES.map( ( mode ) => ( { value: mode , label: I18n.get( "modes." + mode ) } ) ) } ),
        text( "amount" , "paid.amount_label" , fare.amount , { type: "number" , required: true , min: 0 , step: "any" } ),
        text( "currency" , "paid.currency_label" , fare.currency , { required: true , maxLength: 3 } ),
        text( "country" , "paid.country_label" , fare.country , { maxLength: 2 } ),
        text( "cash" , "paid.cash_label" , fare.cash , { type: "checkbox" } ),
        text( "paid_on" , "paid.date_label" , fare.paid_on , { type: "date" , required: true } ),
        text( "origin" , "paid.from_label" , fare.origin , { maxLength: 200 } ),
        text( "destination" , "paid.to_label" , fare.destination , { maxLength: 200 } ),
        text( "km" , "paid.km_label" , fare.meters === null ? "" : fare.meters / 1000 , { type: "number" , min: 0 , step: "any" } ),
        text( "minutes" , "paid.minutes_label" , fare.minutes === null ? "" : fare.minutes , { type: "number" , min: 0 , step: "any" } ),
        text( "notes" , "paid.notes_label" , fare.notes , { maxLength: 1000 } ),
      ],
      save: async ( values ) => {
        const changes = {
          mode: values.mode, amount: values.amount, currency: values.currency.toUpperCase(), country: values.country.toUpperCase(),
          cash: values.cash, paid_on: values.paid_on, origin: values.origin, destination: values.destination, notes: values.notes,
        };
        if ( values.km !== null ) changes.meters = Math.round( values.km * 1000 );
        if ( values.minutes !== null && values.minutes > 0 ) changes.minutes = values.minutes;
        after = await update( changes );
      },
    } );
    if ( !saved || !after ) return;
    const changed = this.fields( after );
    Undo.record( {
      label: I18n.get( "undo.paid_edited" ),
      toast: true,
      undo: async () => { await update( before ); await this.refresh(); },
      redo: async () => { await update( changed ); await this.refresh(); },
    } );
    await this.refresh();
  },

  async remove( fare ) {
    const base = "/api/paid-fares/" + encodeURIComponent( fare.id );
    try {
      await Undo.run( {
        label: I18n.get( "undo.paid_deleted" ),
        toast: true,
        do: async () => { await Api.post( base + "/delete" ); await this.refresh(); },
        undo: async () => { await Api.post( base + "/restore" ); await this.refresh(); },
      } );
    } catch ( error ) {
      App.showError( error.message );
    }
  },
};
