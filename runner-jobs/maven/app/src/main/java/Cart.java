public class Cart {
    public static int total(int first, int second) {
        return Price.cents(first + second);
    }
}
