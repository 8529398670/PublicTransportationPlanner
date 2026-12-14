// Fares & rides: what the planner assumes a taxi, rideshare, tuk-tuk and the
// like cost, by country. Pick a country and its rates show with the defaults
// in place; type over any of them to use your own. An admin can switch to the
// fares shared with everyone in the instance, which a person's own still win
// over, mode by mode.
//
// Only what is typed is kept: a box left empty keeps the rate shown in it (the
// shared fare, or the default), so an override says only what was changed.
const Fares = {
  me: null,
  MODES: [ "taxi" , "rideshare" , "tuk_tuk" , "moto_taxi" , "shared_taxi" , "rental_car" , "other" , "boat" , "scooter" ],
  FIELDS: [ "base" , "per_km" , "per_min" , "minimum" ],
  country: "",
  // Editing the shared fares rather than your own.
  shared: false,
  // The server's answer for this.country: defaults, shared and mine.
  data: null,
  // What the person paid in this.country (/api/paid-fares/summary), by mode.
  paid: {},
  known: [],

  async init( me ) {
    this.me = me;
    Dom.show( Dom.get( "fares-panel" ) , true );
    Dom.onSubmit( Dom.get( "fares-country-form" ) , ( event ) => this.onShow( event ) );
    Dom.onSubmit( Dom.get( "fares-form" ) , ( event ) => this.onSave( event ) );
    Dom.onPress( Dom.get( "fares-reset" ) , () => this.onReset() );
    Dom.get( "fares-country" ).addEventListener( "change" , () => {
      Dom.get( "fares-code" ).value = "";
      return this.select( Dom.get( "fares-country" ).value );
    } );
    if ( App.isAdmin( me ) ) {
      Dom.show( Dom.get( "fares-shared-field" ) , true );
      Dom.get( "fares-shared" ).addEventListener( "change" , ( event ) => {
        this.shared = event.target.checked;
        this.render();
      } );
    }
    await this.loadCountries();
    await this.select( this.firstGuess() );
  },

  // The countries with a table of their own, for the picker. Names come from the
  // browser, in the person's language.
  async loadCountries() {
    let offset = 0;
    const found = [];
    while ( offset !== null && offset !== undefined ) {
      const page = await Api.request( "/api/fares/countries" + Api.query( { offset: offset } ) );
      found.push( ...page.countries );
      offset = page.next;
    }
    this.known = found;
    const names = this.names();
    const options = found
      .map( ( item ) => ( { code: item.country , name: names ? ( names.of( item.country ) || item.country ) : item.country } ) )
      .sort( ( a , b ) => a.name.localeCompare( b.name ) )
      .map( ( item ) => Dom.el( "option" , { text: item.name + " (" + item.code + ")" , attrs: { value: item.code } } ) );
    Dom.get( "fares-country" ).replaceChildren( Dom.el( "option" , { text: "" , attrs: { value: "" } } ) , ...options );
  },

  names() {
    try {
      return new Intl.DisplayNames( [] , { type: "region" } );
    } catch ( error ) {
      return null;
    }
  },

  // The region of the browser's language when it has a table, else the first.
  firstGuess() {
    const region = ( navigator.language || "" ).split( "-" )[ 1 ];
    const codes = this.known.map( ( item ) => item.country );
    if ( region && codes.includes( region.toUpperCase() ) ) return region.toUpperCase();
    return codes.length ? codes[ 0 ] : "US";
  },

  onShow( event ) {
    event.preventDefault();
    const typed = Dom.get( "fares-code" ).value.trim().toUpperCase();
    const code = typed || Dom.get( "fares-country" ).value;
    if ( !/^[A-Z]{2}$/.test( code ) ) {
      Dom.toast( I18n.get( "fares.unknown_country" ) , "error" );
      return Promise.resolve();
    }
    return this.select( code );
  },

  async select( code ) {
    if ( !code ) return;
    try {
      this.data = await Api.request( "/api/fares/defaults" + Api.query( { country: code } ) );
    } catch ( error ) {
      App.showError( error.message );
      return;
    }
    this.country = code;
    await this.loadPaid( code );
    const picker = Dom.get( "fares-country" );
    picker.value = this.known.some( ( item ) => item.country === code ) ? code : "";
    this.render();
  },

  // The summary of the fares the person logged in this country, which a row may
  // offer as a rate. It is only a hint, so a failure leaves the screen as it was.
  async loadPaid( code ) {
    this.paid = {};
    try {
      const data = await Api.request( "/api/paid-fares/summary" + Api.query( { country: code } ) );
      data.summaries.forEach( ( item ) => {
        const key = item.mode + "/" + item.currency;
        this.paid[ key ] = item;
      } );
    } catch ( error ) {
      this.paid = {};
    }
  },

  // --- what applies -----------------------------------------------------------

  // The override being edited, or null.
  scoped() {
    return this.shared ? this.data.shared : this.data.mine;
  },

  // What shows through where nothing is typed: for your own fares the shared
  // ones over the defaults, for the shared fares the defaults.
  underlying() {
    const data = this.data;
    const rates = Object.assign( {} , data.rates );
    let currency = data.currency;
    if ( !this.shared && data.shared ) {
      currency = data.shared.currency;
      Object.assign( rates , data.shared.rates );
    }
    return { currency: currency , rates: rates };
  },

  render() {
    if ( !this.data ) return;
    const own = this.scoped();
    const base = this.underlying();
    const shown = own ? own.currency : base.currency;
    const currency = Dom.get( "fares-currency" );
    currency.value = shown;
    const scope = this.shared ? "fares.scope_shared" : this.data.shared ? "fares.scope_mine_shared" : "fares.scope_mine";
    const notes = [ I18n.get( scope ) ];
    if ( !this.data.known ) notes.push( I18n.get( "fares.tier_note" ) );
    Dom.text( Dom.get( "fares-scope" ) , notes.join( " " ) );
    Dom.swap( Dom.get( "fares-table" ).querySelector( "tbody" ) , ...this.MODES.map( ( mode ) => this.row( mode , own , base ) ) );
    Dom.get( "fares-reset" ).disabled = !own;
  },

  amount( value ) {
    return String( Math.round( value * 10000 ) / 10000 );
  },

  summary( rate , currency ) {
    if ( !rate ) return I18n.get( "fares.no_rate" );
    return I18n.get( "fares.rate_summary" )
      .replace( "{base}" , () => this.amount( rate.base ) )
      .replace( "{per_km}" , () => this.amount( rate.per_km ) )
      .replace( "{per_min}" , () => this.amount( rate.per_min ) )
      .replace( "{minimum}" , () => this.amount( rate.minimum ) )
      .replace( "{currency}" , () => currency );
  },

  row( mode , own , base ) {
    const name = I18n.get( "modes." + mode );
    const mine = own && own.rates[ mode ];
    const shown = base.rates[ mode ];
    const inputs = this.FIELDS.map( ( field ) => {
      const input = Dom.el( "input" , {
        class: "form-control form-control-sm",
        attrs: {
          type: "number", min: "0", step: "any", inputmode: "decimal", "data-mode": mode, "data-field": field,
          "aria-label": name + ": " + I18n.get( "fares.field_" + field ),
          placeholder: shown ? this.amount( shown[ field ] ) : "",
        },
      } );
      if ( mine ) input.value = this.amount( mine[ field ] );
      return Dom.el( "td" , { children: [ input ] } );
    } );
    const currency = own ? own.currency : base.currency;
    return Dom.el( "tr" , { children: [
      Dom.el( "th" , { class: "text-nowrap" , attrs: { scope: "row" } , text: name } ),
      Dom.el( "td" , { class: "small text-body-secondary" , children: [
        Dom.el( "div" , { text: mine ? this.summary( mine , own.currency ) : this.summary( shown , base.currency ) } ),
        this.paidHint( mode , currency , inputs ),
      ].filter( Boolean ) } ),
      ...inputs,
    ] } );
  },

  // "From what you paid (N fares): X/km" with a Use button that types the
  // suggested rate into the row's boxes. Nothing is saved until Save fares.
  // Null when nothing was logged for this ride in the table's currency.
  paidHint( mode , currency , cells ) {
    const found = this.paid[ mode + "/" + currency ];
    if ( !found || !found.distance_count ) return null;
    const text = I18n.get( "fares.paid_hint" )
      .replace( "{count}" , () => String( found.count ) )
      .replace( "{per_km}" , () => String( Math.round( found.rate.per_km * 100 ) / 100 ) )
      .replace( "{currency}" , () => currency );
    return Dom.el( "div" , { class: "d-flex flex-wrap align-items-center gap-2 mt-1" , children: [
      Dom.el( "span" , { text: text } ),
      Dom.el( "button" , {
        class: "btn btn-sm btn-outline-primary py-0",
        attrs: { type: "button" },
        text: I18n.get( "fares.paid_use" ),
        on: { click: () => {
          this.FIELDS.forEach( ( field , index ) => {
            cells[ index ].querySelector( "input" ).value = this.amount( found.rate[ field ] );
          } );
        } },
      } ),
    ] } );
  },

  // --- saving -----------------------------------------------------------------

  // The modes with something typed. A field left empty takes the rate shown
  // for it, so a partly filled row keeps the rest.
  collect() {
    const base = this.underlying();
    const rates = {};
    this.MODES.forEach( ( mode ) => {
      const boxes = this.FIELDS.map( ( field ) => Dom.get( "fares-table" ).querySelector( "input[data-mode='" + mode + "'][data-field='" + field + "']" ) );
      if ( boxes.every( ( box ) => box.value.trim() === "" ) ) return;
      const shown = base.rates[ mode ] || {};
      const rate = {};
      this.FIELDS.forEach( ( field , index ) => {
        const text = boxes[ index ].value.trim();
        rate[ field ] = text === "" ? ( shown[ field ] || 0 ) : Number( text );
      } );
      rates[ mode ] = rate;
    } );
    return rates;
  },

  // Puts an override back, or removes it when there was none: the two halves
  // of every undo here. shared is what was being edited when it happened.
  async apply( code , shared , value ) {
    const root = shared ? "/api/admin/fares/" : "/api/fares/";
    if ( value ) await Api.post( root + encodeURIComponent( code ) + "/set" , { currency: value.currency , rates: value.rates } );
    else await Api.post( root + encodeURIComponent( code ) + "/delete" );
    this.shared = shared;
    if ( this.me && App.isAdmin( this.me ) ) Dom.get( "fares-shared" ).checked = shared;
    await this.select( code );
  },

  snapshot( override ) {
    return override ? { currency: override.currency , rates: JSON.parse( JSON.stringify( override.rates ) ) } : null;
  },

  async onSave( event ) {
    event.preventDefault();
    const currency = Dom.get( "fares-currency" ).value.trim().toUpperCase();
    if ( !/^[A-Z]{3}$/.test( currency ) ) {
      Dom.toast( I18n.get( "fares.bad_currency" ) , "error" );
      return;
    }
    const rates = this.collect();
    const before = this.snapshot( this.scoped() );
    const base = this.underlying();
    if ( !before && Object.keys( rates ).length === 0 && currency === base.currency ) {
      Dom.toast( I18n.get( "ui.unchanged" ) , "ok" );
      return;
    }
    const code = this.country;
    const shared = this.shared;
    const next = { currency: currency , rates: rates };
    try {
      await Undo.run( {
        label: I18n.get( "undo.fares_saved" ),
        do: () => this.apply( code , shared , next ),
        undo: () => this.apply( code , shared , before ),
      } );
    } catch ( error ) {
      App.showError( error.message );
      return;
    }
    Undo.saved( Dom.get( "fares-form" ) );
    Dom.toast( I18n.get( "fares.saved" ) , "ok" );
  },

  async onReset() {
    const before = this.snapshot( this.scoped() );
    if ( !before ) return;
    const code = this.country;
    const shared = this.shared;
    try {
      await Undo.run( {
        label: I18n.get( "undo.fares_reset" ),
        toast: true,
        do: () => this.apply( code , shared , null ),
        undo: () => this.apply( code , shared , before ),
      } );
    } catch ( error ) {
      App.showError( error.message );
    }
  },
};
