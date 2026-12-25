public class Price {
    public static int cents(int units) {
        return units * (units >= 10 ? 90 : 100);
    }
}
